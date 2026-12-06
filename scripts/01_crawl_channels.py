"""Step 1: Metadata-only YouTube crawler for ProMedia Tajdid, Suara Sunnah, and Firanda Andirja.

Uses yt-dlp --flat-playlist --dump-json (zero video/audio downloads, zero API key needed).
"""

import json
import subprocess
import sys
from pathlib import Path

from surahs_114 import detect_surahs, is_tadabbur_context

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
YTDLP = str(ROOT / ".venv" / "bin" / "yt-dlp")

CHANNELS = [
    {
        "priority": 1,
        "slug": "promedia_tajdid",
        "name": "ProMedia Tajdid",
        "url": "https://www.youtube.com/@PROmediaTAJDIDofficial",
    },
    {
        "priority": 2,
        "slug": "suara_sunnah",
        "name": "Suara Sunnah",
        "url": "https://www.youtube.com/@suarasunnah",
    },
    {
        "priority": 3,
        "slug": "firanda_andirja",
        "name": "Firanda Andirja",
        "url": "https://www.youtube.com/@FirandaAndirjaOfficial",
    },
]


def run_ytdlp_flat(url: str) -> list[dict]:
    cmd = [
        YTDLP,
        "--flat-playlist",
        "--dump-json",
        "--no-warnings",
        "--ignore-errors",
        url,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    items = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return items


def crawl_channel(ch: dict) -> None:
    slug = ch["slug"]
    name = ch["name"]
    base_url = ch["url"]
    print(f"\n=== [{ch['priority']}] Crawling {name} ({base_url}) ===", flush=True)

    # 1. Crawl Playlists Index
    pl_index_path = RAW_DIR / f"{slug}_playlists_index.jsonl"
    if pl_index_path.exists() and pl_index_path.stat().st_size > 0:
        print(f"  -> Using cached playlists index: {pl_index_path.name}", flush=True)
        playlists = [json.loads(l) for l in pl_index_path.read_text().splitlines() if l.strip()]
    else:
        print("  -> Fetching /playlists index...", flush=True)
        playlists = run_ytdlp_flat(f"{base_url}/playlists")
        with pl_index_path.open("w", encoding="utf-8") as f:
            for item in playlists:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        print(f"  -> Found {len(playlists)} total playlists", flush=True)

    # 2. Fetch video lists ONLY for Tadabbur / Tafsir / Surah playlists
    pl_items_path = RAW_DIR / f"{slug}_playlist_items.json"
    if pl_items_path.exists() and pl_items_path.stat().st_size > 0:
        print(f"  -> Using cached playlist items: {pl_items_path.name}", flush=True)
    else:
        relevant_playlists = []
        for pl in playlists:
            title = pl.get("title") or ""
            if is_tadabbur_context(title) or detect_surahs(title):
                relevant_playlists.append(pl)
        print(
            f"  -> {len(relevant_playlists)}/{len(playlists)} playlists match Tadabbur/Tafsir/Surah keywords. Fetching episodes...",
            flush=True,
        )
        pl_details = []
        for idx, pl in enumerate(relevant_playlists, 1):
            pl_id = pl.get("id")
            pl_title = pl.get("title") or ""
            pl_url = pl.get("url") or f"https://www.youtube.com/playlist?list={pl_id}"
            print(f"     [{idx}/{len(relevant_playlists)}] {pl_title}", flush=True)
            episodes = run_ytdlp_flat(pl_url)
            pl_details.append(
                {
                    "playlist_id": pl_id,
                    "playlist_title": pl_title,
                    "playlist_url": pl_url,
                    "episode_count": len(episodes),
                    "episodes": [
                        {
                            "video_id": e.get("id"),
                            "title": e.get("title") or "",
                            "duration": e.get("duration"),
                            "url": f"https://www.youtube.com/watch?v={e.get('id')}" if e.get("id") else e.get("url"),
                        }
                        for e in episodes
                        if e.get("id")
                    ],
                }
            )
        pl_items_path.write_text(json.dumps(pl_details, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  -> Saved {len(pl_details)} playlist details to {pl_items_path.name}", flush=True)

    # 3. Crawl Channel /videos (flat metadata for standalone > 60 min Surah videos)
    videos_path = RAW_DIR / f"{slug}_videos.jsonl"
    if videos_path.exists() and videos_path.stat().st_size > 0:
        print(f"  -> Using cached /videos list: {videos_path.name}", flush=True)
    else:
        print("  -> Fetching /videos metadata (flat-playlist)...", flush=True)
        videos = run_ytdlp_flat(f"{base_url}/videos")
        with videos_path.open("w", encoding="utf-8") as f:
            for v in videos:
                rec = {
                    "video_id": v.get("id"),
                    "title": v.get("title") or "",
                    "duration": v.get("duration"),
                    "url": f"https://www.youtube.com/watch?v={v.get('id')}" if v.get("id") else v.get("url"),
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"  -> Saved {len(videos)} videos metadata to {videos_path.name}", flush=True)

    # 4. Crawl Channel /streams (Live tab) for full-length lectures (especially Suara Sunnah)
    if slug == "suara_sunnah":
        streams_path = RAW_DIR / f"{slug}_streams.jsonl"
        if streams_path.exists() and streams_path.stat().st_size > 0:
            print(f"  -> Using cached /streams list: {streams_path.name}", flush=True)
        else:
            print("  -> Fetching /streams (Live tab) metadata...", flush=True)
            streams = run_ytdlp_flat(f"{base_url}/streams")
            with streams_path.open("w", encoding="utf-8") as f:
                for v in streams:
                    rec = {
                        "video_id": v.get("id"),
                        "title": v.get("title") or "",
                        "duration": v.get("duration"),
                        "url": f"https://www.youtube.com/watch?v={v.get('id')}" if v.get("id") else v.get("url"),
                    }
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"  -> Saved {len(streams)} streams metadata to {streams_path.name}", flush=True)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    targets = sys.argv[1:] if len(sys.argv) > 1 else [c["slug"] for c in CHANNELS]
    for ch in CHANNELS:
        if ch["slug"] in targets:
            crawl_channel(ch)
    print("\nCrawl complete!", flush=True)


if __name__ == "__main__":
    main()
