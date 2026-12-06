"""Step 3: Extract YouTube captions (.vtt) for Deaf-accessible transcripts & Busy-mode summaries.

Zero video downloads! Uses yt-dlp --skip-download --write-auto-sub --write-sub.

Usage:
  .venv/bin/python scripts/03_extract_captions.py --surah 56
  .venv/bin/python scripts/03_extract_captions.py --surah 112 113 114
  .venv/bin/python scripts/03_extract_captions.py --limit 5
"""

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "data" / "catalog" / "surah_catalog.json"
TRANSCRIPTS_DIR = ROOT / "docs" / "data" / "transcripts"
SUMMARIES_DIR = ROOT / "docs" / "data" / "summaries"
INDEX_PATH = ROOT / "docs" / "data" / "summaries_index.json"
YTDLP = str(ROOT / ".venv" / "bin" / "yt-dlp")

TIME_RE = re.compile(r"(\d{2}):(\d{2}):(\d{2})\.(\d{3})\s+-->\s+(\d{2}):(\d{2}):(\d{2})\.(\d{3})")
TAG_RE = re.compile(r"<[^>]+>")


def to_seconds(h: str, m: str, s: str) -> int:
    return int(h) * 3600 + int(m) * 60 + int(s)


def parse_vtt(vtt_text: str) -> list[dict]:
    """Parse WebVTT into clean, deduplicated timestamped segments (~15-30s chunks for easy reading)."""
    raw_cues = []
    lines = vtt_text.splitlines()
    i = 0
    while i < len(lines):
        m = TIME_RE.search(lines[i])
        if m:
            start = to_seconds(m.group(1), m.group(2), m.group(3))
            end = to_seconds(m.group(5), m.group(6), m.group(7))
            i += 1
            text_parts = []
            while i < len(lines) and lines[i].strip():
                cleaned = TAG_RE.sub("", lines[i]).strip()
                if cleaned:
                    text_parts.append(cleaned)
                i += 1
            text = " ".join(text_parts).strip()
            if text and (not raw_cues or raw_cues[-1]["text"] != text):
                raw_cues.append({"start": start, "end": end, "text": text})
        else:
            i += 1

    # Merge rolling YouTube auto-caption lines into readable paragraphs (~25 seconds each)
    paragraphs = []
    for cue in raw_cues:
        if not paragraphs or (cue["start"] - paragraphs[-1]["start"] >= 25):
            paragraphs.append({"start": cue["start"], "text": cue["text"]})
        else:
            prev = paragraphs[-1]["text"]
            # Avoid duplicating overlapping auto-caption prefixes
            if cue["text"] not in prev:
                paragraphs[-1]["text"] = f"{prev} {cue['text']}".strip()
    return paragraphs


def extract_for_video(video_id: str, title: str, surah_name: str, channel: str) -> bool:
    url = f"https://www.youtube.com/watch?v={video_id}"
    with tempfile.TemporaryDirectory() as tmp:
        out_tpl = str(Path(tmp) / "%(id)s.%(ext)s")
        cmd = [
            YTDLP,
            "--skip-download",
            "--write-sub",
            "--write-auto-sub",
            "--sub-lang",
            "ms,id,en",
            "--sub-format",
            "vtt",
            "--no-warnings",
            "-o",
            out_tpl,
            url,
        ]
        subprocess.run(cmd, capture_output=True, text=True)
        vtt_files = sorted(Path(tmp).glob(f"{video_id}*.vtt"))
        if not vtt_files:
            print(f"  [!] No captions available for {video_id} ({title[:50]})")
            return False

        # Prefer Malay (ms), then Indonesian (id), then English (en)
        chosen = vtt_files[0]
        for lang in (".ms.", ".id.", ".en."):
            for f in vtt_files:
                if lang in f.name:
                    chosen = f
                    break

        lang_code = chosen.name.split(".")[-2]
        segments = parse_vtt(chosen.read_text(encoding="utf-8", errors="ignore"))
        if not segments:
            return False

        TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
        SUMMARIES_DIR.mkdir(parents=True, exist_ok=True)

        transcript_obj = {
            "video_id": video_id,
            "language": lang_code,
            "segment_count": len(segments),
            "segments": segments,
        }
        (TRANSCRIPTS_DIR / f"{video_id}.json").write_text(
            json.dumps(transcript_obj, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # Create structured summary template if not already authored
        summary_path = SUMMARIES_DIR / f"{video_id}.json"
        if not summary_path.exists():
            preview_excerpt = " ".join(s["text"] for s in segments[:3])[:320].strip()
            summary_obj = {
                "video_id": video_id,
                "surah_name": surah_name,
                "source_channel": channel,
                "title": title,
                "reading_time_minutes": max(2, len(segments) // 8),
                "verified": False,
                "tldr": [
                    f"Kuliah tadabbur {surah_name} daripada {channel}.",
                    "Transkrip penuh berstempel masa tersedia pada tab Transkrip untuk bacaan terus (mesra OKU pendengaran).",
                    f"Petikan pembukaan: \"{preview_excerpt}...\"",
                ],
                "key_takeaways": [
                    "Ringkasan penuh sedang disemak. Gunakan tab Transkrip untuk membaca teks penuh atau klik mana-mana masa untuk melompat terus ke bahagian video."
                ],
                "actionable_reflections": [
                    "Catat satu ayat utama daripada kuliah ini untuk diamalkan hari ini."
                ],
            }
            summary_path.write_text(
                json.dumps(summary_obj, ensure_ascii=False, indent=2), encoding="utf-8"
            )

        print(f"  [OK] {video_id} ({lang_code}): {len(segments)} transcript blocks saved.")
        return True


def rebuild_index() -> None:
    TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARIES_DIR.mkdir(parents=True, exist_ok=True)
    index = {
        "transcripts": sorted(p.stem for p in TRANSCRIPTS_DIR.glob("*.json")),
        "summaries": sorted(p.stem for p in SUMMARIES_DIR.glob("*.json")),
    }
    INDEX_PATH.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Updated {INDEX_PATH} ({len(index['transcripts'])} transcripts, {len(index['summaries'])} summaries)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract YouTube captions for Tadabbur catalog.")
    parser.add_argument("--surah", type=int, nargs="*", help="Specific Surah number(s) to extract (e.g. --surah 56 112)")
    parser.add_argument("--limit", type=int, default=5, help="Max videos to extract per run (default: 5)")
    args = parser.parse_args()

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    count = 0
    for entry in catalog:
        if args.surah and entry["surah_number"] not in args.surah:
            continue
        for ep in entry["episodes"]:
            if count >= args.limit:
                break
            vid = ep["video_id"]
            if (TRANSCRIPTS_DIR / f"{vid}.json").exists():
                continue
            ok = extract_for_video(vid, ep["title"], entry["surah_name"], entry["source_channel"])
            if ok:
                count += 1
        if count >= args.limit:
            break

    rebuild_index()


if __name__ == "__main__":
    main()
