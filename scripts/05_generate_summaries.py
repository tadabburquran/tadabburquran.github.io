"""Step 5: Generate Deaf-accessible timestamped transcripts & Busy-mode Tadabbur summaries via Gemini API.

Audio-only ephemeral pipeline (zero video downloads, zero media retained):
1. If a YouTube .vtt transcript already exists in docs/data/transcripts/{video_id}.json,
   passes the transcript text to Gemini to craft a rich structured summary.
2. Otherwise, fetches temporary low-bitrate audio into a temp directory via yt-dlp,
   uploads to Gemini Files API, generates BOTH the structured Busy-mode summary AND
   chronological timestamped transcript segments via gemini-4-hydrogen, and immediately
   deletes both the local temp audio and remote Gemini File.

Usage:
  .venv/bin/python scripts/05_generate_summaries.py --surah 18 36 56 67 112
  .venv/bin/python scripts/05_generate_summaries.py --surah 56 --episodes-per-surah 2
  .venv/bin/python scripts/05_generate_summaries.py --surah 112 --overwrite
"""

import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from google import genai
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "data" / "catalog" / "surah_catalog.json"
TRANSCRIPTS_DIR = ROOT / "docs" / "data" / "transcripts"
SUMMARIES_DIR = ROOT / "docs" / "data" / "summaries"
INDEX_PATH = ROOT / "docs" / "data" / "summaries_index.json"
YTDLP = str(ROOT / ".venv" / "bin" / "yt-dlp")

MIME_BY_EXT = {
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".mp3": "audio/mpeg",
    ".webm": "audio/webm",
    ".opus": "audio/ogg",
    ".ogg": "audio/ogg",
    ".wav": "audio/wav",
}


class TranscriptSegment(BaseModel):
    start: int = Field(description="Start timestamp in integer seconds from the beginning of the lecture.")
    text: str = Field(description="Clear, detailed Bahasa Melayu transcription/summary of what the speaker explains in this segment, including key Quranic verses or Arabic terms mentioned.")


class SummaryOnlyOutput(BaseModel):
    reading_time_minutes: int = Field(description="Estimated reading time of this summary in minutes (typically 2 to 5).")
    tldr: list[str] = Field(description="3 to 4 concise Bahasa Melayu bullet points capturing the core theme of this lecture for busy readers.")
    key_takeaways: list[str] = Field(description="5 to 7 substantive tadabbur/tafsir lessons specifically taught in this lecture, citing ayat numbers or concepts discussed by the speaker.")
    actionable_reflections: list[str] = Field(description="3 to 4 practical, concrete daily reflections or actions inspired by the lecture.")


class FullLectureOutput(SummaryOnlyOutput):
    language: str = Field(description="Primary spoken language code of the lecture, e.g. 'ms' for Malay or 'id' for Indonesian.")
    segments: list[TranscriptSegment] = Field(
        description="18 to 28 chronological timestamped segments spanning the full lecture from start to end, so Deaf/HoH readers can read every key explanation and jump to any timestamp."
    )


INDEX_LOCK = threading.Lock()


def rebuild_index() -> None:
    with INDEX_LOCK:
        TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
        SUMMARIES_DIR.mkdir(parents=True, exist_ok=True)
        index = {
            "transcripts": sorted(p.stem for p in TRANSCRIPTS_DIR.glob("*.json")),
            "summaries": sorted(p.stem for p in SUMMARIES_DIR.glob("*.json")),
        }
        INDEX_PATH.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Updated {INDEX_PATH.name} ({len(index['transcripts'])} transcripts, {len(index['summaries'])} summaries)", flush=True)


def fetch_ephemeral_audio(youtube_url: str, tmp_dir: Path) -> Path:
    """Download lowest-bitrate audio track only into tmp_dir (no video, no transcoding)."""
    out_tpl = str(tmp_dir / "%(id)s.%(ext)s")
    cmd = [
        YTDLP,
        "--compat-options",
        "no-certifi",
        "-f",
        "worstaudio[ext=m4a]/worstaudio[ext=webm]/worstaudio/ba",
        "--no-playlist",
        "--no-warnings",
        "-o",
        out_tpl,
        youtube_url,
    ]
    env = os.environ.copy()
    if env.get("SSL_CERT_FILE") and not env.get("REQUESTS_CA_BUNDLE"):
        env["REQUESTS_CA_BUNDLE"] = env["SSL_CERT_FILE"]
    res = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if res.returncode != 0:
        raise RuntimeError(f"yt-dlp audio fetch failed: {res.stderr.strip()[:300]}")
    files = [p for p in tmp_dir.iterdir() if p.is_file() and not p.name.endswith(".part")]
    if not files:
        raise RuntimeError("yt-dlp produced no audio file")
    return files[0]


def generate_for_episode(
    client: genai.Client,
    model: str,
    surah_name: str,
    channel: str,
    ep: dict,
    overwrite: bool = False,
) -> bool:
    vid = ep["video_id"]
    title = ep["title"]
    yt_url = ep["youtube_url"]
    dur_min = max(1, int(ep.get("duration_seconds") or 0) // 60)

    summary_path = SUMMARIES_DIR / f"{vid}.json"
    transcript_path = TRANSCRIPTS_DIR / f"{vid}.json"

    if summary_path.exists() and transcript_path.exists() and not overwrite:
        print(f"  [skip] {vid} already has summary & transcript.", flush=True)
        return False

    TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARIES_DIR.mkdir(parents=True, exist_ok=True)

    has_existing_transcript = transcript_path.exists() and not overwrite

    if has_existing_transcript:
        tr_data = json.loads(transcript_path.read_text(encoding="utf-8"))
        tr_text = "\n".join(f"[{s['start']}s] {s['text']}" for s in tr_data.get("segments", []))
        prompt = (
            f"Anda ialah editor tadabbur Al-Quran yang teliti. Berdasarkan transkrip kuliah berikut:\n"
            f"- Surah: {surah_name}\n"
            f"- Tajuk: {title}\n"
            f"- Saluran: {channel}\n"
            f"- Durasi: ~{dur_min} minit\n\n"
            "Hasilkan ringkasan berstruktur dalam Bahasa Melayu yang jelas, sopan, dan setia kepada isi kuliah "
            "(tanpa mereka-reka dalil yang tidak disebut). Sertakan:\n"
            "1. `tldr`: 3–4 poin ringkas untuk pembaca sibuk.\n"
            "2. `key_takeaways`: 5–7 pengajaran tadabbur utama yang dihuraikan penceramah.\n"
            "3. `actionable_reflections`: 3–4 amalan atau refleksi praktikal harian.\n\n"
            f"TRANSKRIP:\n{tr_text[:45000]}"
        )
        interaction = client.interactions.create(
            model=model,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": SummaryOnlyOutput.model_json_schema(),
            },
        )
        parsed = SummaryOnlyOutput.model_validate_json(interaction.output_text)
        summary_obj = {
            "video_id": vid,
            "surah_name": surah_name,
            "source_channel": channel,
            "title": title,
            "reading_time_minutes": parsed.reading_time_minutes,
            "verified": False,
            "generated_by": model,
            "tldr": parsed.tldr,
            "key_takeaways": parsed.key_takeaways,
            "actionable_reflections": parsed.actionable_reflections,
        }
        summary_path.write_text(json.dumps(summary_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"  [OK] {vid} summary generated from existing transcript.", flush=True)
        return True

    # Ephemeral audio-only analysis via Gemini Files API + gemini-4-hydrogen
    prompt = (
        f"Anda ialah penyunting tadabbur Al-Quran untuk platform mesra OKU pendengaran dan pembaca sibuk.\n"
        f"Dengar dan fahami audio kuliah ini:\n"
        f"- Surah: {surah_name}\n"
        f"- Tajuk: {title}\n"
        f"- Saluran: {channel}\n"
        f"- Durasi: ~{dur_min} minit\n\n"
        "Tulis output JSON dalam Bahasa Melayu yang jelas, tepat, dan setia kepada penyampaian sebenar penceramah:\n"
        "1. `tldr`: 3–4 poin ringkas merangkumi tema utama kuliah.\n"
        "2. `key_takeaways`: 5–7 pengajaran tadabbur/tafsir utama beserta rujukan ayat yang dibincangkan.\n"
        "3. `actionable_reflections`: 3–4 amalan atau refleksi praktikal harian.\n"
        "4. `segments`: 18–28 segmen kronologi berstempel masa (`start` dalam saat integer, menaik dari awal hingga akhir kuliah) "
        "yang meringkaskan huraian penceramah secara terperinci bagi setiap fasa kuliah agar pembaca OKU pendengaran dapat mengikuti "
        "keseluruhan aliran kuliah dan klik mana-mana masa untuk melompat terus ke bahagian video tersebut.\n"
        "Pastikan setiap `start` adalah saat sebenar dalam julat durasi audio dan dalam susunan menaik."
    )

    print(f"  [1/3] Fetching ephemeral audio for {vid} (~{dur_min}m): {title[:60]}...", flush=True)
    t0 = time.time()
    uploaded = None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            audio_path = fetch_ephemeral_audio(yt_url, Path(tmp))
            size_mb = audio_path.stat().st_size / (1024 * 1024)
            mime_type = MIME_BY_EXT.get(audio_path.suffix.lower(), "audio/mp4")
            print(f"  [2/3] Uploading {audio_path.name} ({size_mb:.1f} MB, {mime_type}) to Gemini...", flush=True)
            uploaded = client.files.upload(file=str(audio_path), config={"mime_type": mime_type})
            while getattr(uploaded, "state", None) and getattr(uploaded.state, "name", None) == "PROCESSING":
                time.sleep(2)
                uploaded = client.files.get(name=uploaded.name)

            print(f"  [3/3] Generating summary + timestamped transcript with {model}...", flush=True)
            interaction = client.interactions.create(
                model=model,
                input=[
                    {"type": "text", "text": prompt},
                    {
                        "type": "audio",
                        "uri": uploaded.uri,
                        "mime_type": uploaded.mime_type or mime_type,
                    },
                ],
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": FullLectureOutput.model_json_schema(),
                },
            )
    finally:
        if uploaded is not None:
            try:
                client.files.delete(name=uploaded.name)
            except Exception:
                pass

    parsed = FullLectureOutput.model_validate_json(interaction.output_text)

    max_sec = int(ep.get("duration_seconds") or 0)
    clean_segments = []
    for seg in sorted(parsed.segments, key=lambda s: s.start):
        sec = max(0, int(seg.start))
        if max_sec > 0 and sec > max_sec:
            sec = max_sec - 5
        text = seg.text.strip()
        if text:
            clean_segments.append({"start": sec, "text": text})

    transcript_obj = {
        "video_id": vid,
        "language": parsed.language or "ms",
        "source": f"gemini_audio_{model}",
        "segment_count": len(clean_segments),
        "segments": clean_segments,
    }
    transcript_path.write_text(json.dumps(transcript_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary_obj = {
        "video_id": vid,
        "surah_name": surah_name,
        "source_channel": channel,
        "title": title,
        "reading_time_minutes": parsed.reading_time_minutes,
        "verified": False,
        "generated_by": model,
        "tldr": parsed.tldr,
        "key_takeaways": parsed.key_takeaways,
        "actionable_reflections": parsed.actionable_reflections,
    }
    summary_path.write_text(json.dumps(summary_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    elapsed = time.time() - t0
    print(f"  [OK] {vid} done in {elapsed:.1f}s ({len(clean_segments)} segments + summary).", flush=True)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Gemini summaries & timestamped transcripts for Tadabbur Hub.")
    parser.add_argument("--surah", type=int, nargs="+", required=True, help="Surah number(s), e.g. --surah 18 36 56 67 112")
    parser.add_argument("--episodes-per-surah", type=int, default=1, help="Episodes to process per Surah (0 = all, default: 1)")
    parser.add_argument("--model", default="gemini-4-hydrogen", help="Gemini model ID (default: gemini-4-hydrogen)")
    parser.add_argument("--workers", type=int, default=1, help="Parallel worker threads (default: 1)")
    parser.add_argument("--overwrite", action="store_true", help="Regenerate even if files already exist")
    args = parser.parse_args()

    catalog = {c["surah_number"]: c for c in json.loads(CATALOG_PATH.read_text(encoding="utf-8"))}

    jobs: list[tuple[dict, dict]] = []
    for s_num in args.surah:
        entry = catalog.get(s_num)
        if not entry:
            print(f"[!] Surah {s_num:03d} not found in catalog, skipping.", flush=True)
            continue
        eps = entry["episodes"]
        if args.episodes_per_surah > 0:
            eps = eps[: args.episodes_per_surah]
        for ep in eps:
            jobs.append((entry, ep))

    def run_job(job: tuple[dict, dict]) -> bool:
        entry, ep = job
        client = genai.Client()
        print(f"\n=== Surah {entry['surah_number']:03d} {entry['surah_name']} ({entry['source_channel']}) ===", flush=True)
        try:
            ok = generate_for_episode(
                client=client,
                model=args.model,
                surah_name=entry["surah_name"],
                channel=entry["source_channel"],
                ep=ep,
                overwrite=args.overwrite,
            )
            if ok:
                rebuild_index()
            return ok
        except Exception as exc:
            print(f"  [ERR] Failed on {ep['video_id']}: {exc}", file=sys.stderr, flush=True)
            return False

    processed = 0
    if args.workers > 1 and len(jobs) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            for ok in pool.map(run_job, jobs):
                if ok:
                    processed += 1
    else:
        for job in jobs:
            if run_job(job):
                processed += 1

    rebuild_index()
    print(f"\nCompleted. Newly generated: {processed}", flush=True)


if __name__ == "__main__":
    main()
