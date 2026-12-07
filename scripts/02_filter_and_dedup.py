"""Step 2: Filter, classify by 114 Surahs, deduplicate (Option 1A Priority), and generate report.

Handles:
  - Dedicated Surah playlists (e.g., ProMedia Tajdid's "Tadabbur Surah Al-Baqarah")
  - Juz playlists (e.g., Firanda Andirja's "Tafsir Juz 1, 2 & 3") by grouping episodes per Surah
  - Channel /videos AND /streams (Live tab, e.g., Suara Sunnah's full-length lectures)

Rules (Option 1A + Medium Series Merge):
  - Channel Priority: 1. ProMedia Tajdid -> 2. Suara Sunnah -> 3. Firanda Andirja
  - Track 1 (Series): > 10 videos (> 40 mins each) for a Surah
  - Track 3 (Medium Series — Merged): 2..10 videos (> 40 mins each) for a Surah
  - Track 2 (Standalone): 1 video (> 60 mins) covering a Surah
  - Strict Deduplication: 1 Surah = 1 Canonical Source across all channels.
"""

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from surahs_114 import SURAH_BY_NUM, detect_surahs, is_tadabbur_context

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
CATALOG_DIR = ROOT / "data" / "catalog"
REPORTS_DIR = ROOT / "data" / "reports"
WEB_DATA_DIR = ROOT / "docs" / "data"

CHANNELS = [
    {"priority": 1, "slug": "promedia_tajdid", "name": "ProMedia Tajdid", "url": "https://www.youtube.com/@PROmediaTAJDIDofficial"},
    {"priority": 2, "slug": "suara_sunnah", "name": "Suara Sunnah", "url": "https://www.youtube.com/@suarasunnah"},
    {"priority": 3, "slug": "firanda_andirja", "name": "Firanda Andirja", "url": "https://www.youtube.com/@FirandaAndirjaOfficial"},
    {"priority": 4, "slug": "abu_anas_madani", "name": "Abu Anas Madani", "url": "https://www.youtube.com/channel/UCGT4PFIcawWxaBcjH8JY4Vw"},
]

MIN_SERIES_EPISODE_SEC = 40 * 60       # > 40 mins (2400s)
MIN_SERIES_COUNT = 10                  # > 10 videos (i.e., >= 11)
MIN_STANDALONE_SEC = 60 * 60           # > 60 mins (3600s)
MIN_SHORT_JUZ_AMMA_SEC = 25 * 60       # >= 25 mins (1500s) for short Juz Amma Surahs (93-114)
SHORT_JUZ_AMMA_START = 93              # Ad-Duha (93) through An-Nas (114)

EXCLUDE_TITLE_RE = re.compile(
    r"\b("
    r"bacaan\s+surah|tilawah|murattal|murottal|tahsin|solat\s+tarawih|"
    r"sahih\s+muslim|bulughul\s+maram|miskat\s+masobih|usul\s+tafsir|"
    r"teknik\s+tepat\s+tadabbur|seminar\s+qiyamah|ayat\s*&\s*surah\s+yang\s+sunnah\s+dibaca|"
    r"ilmu\s+qiraat|riwayat\s+syu'bah|syarah\s+aqidah|aqidah\s+tahawiyah|"
    r"fiqh\s+doa|hishnul\s+muslim|hisnul\s+muslim|kaedah\s+mendidik\s+anak|"
    r"solat\s+tapi\s+tak\s+baca|hadith2\s+berkaitan|khutbah|"
    r"apa\s+yang\s+ada\s+setelah\s+ibadah\s+haji|ijtimak\s+pengajian\s+hadith"
    r")\b",
    re.IGNORECASE,
)

TRACK_RANK = {
    "track_1_playlist_gt10": 0,
    "track_3_medium_2to10": 1,
    "track_2_standalone_gt60m": 2,
    "track_4_short_juz_amma": 3,
}

DATE_DMY_RE = re.compile(r"\b(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{4})\b")
SIRI_NUM_RE = re.compile(r"\b(?:siri(?:\s+ke)?|bahagian|bhg|part|episod)\s*[-:.#]?\s*(\d+)\b|#(\d+)\b", re.IGNORECASE)
SIRI_WORD_MAP = {"pertama": 1, "kedua": 2, "ketiga": 3, "keempat": 4, "kelima": 5}
SIRI_WORD_RE = re.compile(r"\bsiri\s+(pertama|kedua|ketiga|keempat|kelima)\b", re.IGNORECASE)


def sort_episodes_chronologically(episodes: list[dict]) -> list[dict]:
    """Sort virtual-series episodes chronologically (oldest first) using title dates & Siri numbers.

    YouTube /videos and /streams are returned newest-first, so we reverse the original index
    as the tie-breaker / fallback when no date is present.
    """
    n = len(episodes)

    def sort_key(item: tuple[int, dict]) -> tuple:
        orig_idx, ep = item
        title = ep.get("title") or ""
        date_key = None
        m_date = DATE_DMY_RE.search(title)
        if m_date:
            d, mo, y = int(m_date.group(1)), int(m_date.group(2)), int(m_date.group(3))
            if y == 220:  # fix known typo '0220' -> 2020
                y = 2020
            if 2005 <= y <= 2030 and 1 <= mo <= 12 and 1 <= d <= 31:
                date_key = (y, mo, d)

        siri_num = None
        m_siri = SIRI_NUM_RE.search(title)
        if m_siri:
            siri_num = int(m_siri.group(1) or m_siri.group(2))
        else:
            m_word = SIRI_WORD_RE.search(title)
            if m_word:
                siri_num = SIRI_WORD_MAP[m_word.group(1).lower()]

        # Dated items sort chronologically; undated items keep reverse-YouTube order after/with Siri order
        if date_key is not None:
            return (0, date_key, siri_num if siri_num is not None else 9999, n - orig_idx)
        return (1, (9999, 12, 31), siri_num if siri_num is not None else 9999, n - orig_idx)

    return [ep for _, ep in sorted(enumerate(episodes), key=sort_key)]


def fmt_duration(seconds: int | float | None) -> str:
    if not seconds:
        return "0m"
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m = rem // 60
    return f"{h}h {m:02d}m" if h else f"{m}m"


def is_excluded(title: str) -> bool:
    return bool(EXCLUDE_TITLE_RE.search(title or ""))


def make_episode_obj(e: dict) -> dict:
    vid = e["video_id"]
    return {
        "video_id": vid,
        "title": e["title"],
        "duration_seconds": int(e.get("duration") or 0),
        "youtube_url": e.get("url") or f"https://www.youtube.com/watch?v={vid}",
        "embed_url": f"https://www.youtube-nocookie.com/embed/{vid}",
    }


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def collect_candidates() -> tuple[list[dict], dict]:
    candidates = []
    stats = {}

    for ch in CHANNELS:
        slug = ch["slug"]
        pl_path = RAW_DIR / f"{slug}_playlist_items.json"
        vid_path = RAW_DIR / f"{slug}_videos.jsonl"
        stream_path = RAW_DIR / f"{slug}_streams.jsonl"

        playlists = json.loads(pl_path.read_text(encoding="utf-8")) if pl_path.exists() else []
        videos_raw = load_jsonl(vid_path)
        streams_raw = load_jsonl(stream_path)

        # Merge /videos + /streams deduplicated by video_id
        merged_vids = {}
        for v in videos_raw + streams_raw:
            vid = v.get("video_id")
            if vid and vid not in merged_vids:
                merged_vids[vid] = v
        all_videos = list(merged_vids.values())

        ch_stats = {
            "total_relevant_playlists": len(playlists),
            "total_videos_scanned": len(videos_raw),
            "total_streams_scanned": len(streams_raw),
            "track1_series": 0,
            "track3_medium": 0,
            "track2_standalone": 0,
            "track4_short_juz_amma": 0,
        }

        seen_playlist_vids: set[str] = set()

        # --- 1. Process Playlists (single-Surah AND Juz playlists) ---
        for pl in playlists:
            pl_title = pl.get("playlist_title") or ""
            if is_excluded(pl_title):
                continue
            eps = pl.get("episodes", [])
            if not eps:
                continue

            title_surahs = detect_surahs(pl_title)
            if len(title_surahs) == 1 and not any(sep in pl_title for sep in (",", "&")):
                grouped = {title_surahs[0]: [e for e in eps if not is_excluded(e.get("title", ""))]}
            else:
                grouped = defaultdict(list)
                for e in eps:
                    if is_excluded(e.get("title", "")):
                        continue
                    e_surahs = detect_surahs(e.get("title", ""))
                    max_s = 3 if e_surahs and all(s >= 90 for s in e_surahs) else 2
                    if 1 <= len(e_surahs) <= max_s:
                        for s in e_surahs:
                            grouped[s].append(e)

            for s_num, s_eps in grouped.items():
                uniq = {}
                for e in s_eps:
                    if e.get("video_id") and e["video_id"] not in uniq:
                        uniq[e["video_id"]] = e
                s_eps = list(uniq.values())
                if not s_eps:
                    continue
                for e in s_eps:
                    seen_playlist_vids.add(e["video_id"])

                qualifying_gt40 = [e for e in s_eps if (e.get("duration") or 0) > MIN_SERIES_EPISODE_SEC]
                qualifying_gt60 = [e for e in s_eps if (e.get("duration") or 0) > MIN_STANDALONE_SEC]
                qualifying_short = [e for e in s_eps if (e.get("duration") or 0) >= MIN_SHORT_JUZ_AMMA_SEC]
                total_dur = sum(int(e.get("duration") or 0) for e in s_eps)

                if len(qualifying_gt40) > MIN_SERIES_COUNT:
                    ch_stats["track1_series"] += 1
                    candidates.append(
                        {
                            "surah_number": s_num,
                            "surah_name": SURAH_BY_NUM[s_num],
                            "channel_priority": ch["priority"],
                            "source_channel": ch["name"],
                            "source_channel_url": ch["url"],
                            "track": "track_1_playlist_gt10",
                            "playlist_id": pl["playlist_id"],
                            "playlist_title": pl_title,
                            "playlist_url": pl["playlist_url"],
                            "episode_count": len(s_eps),
                            "qualifying_gt40m_count": len(qualifying_gt40),
                            "total_duration_seconds": total_dur,
                            "episodes": [make_episode_obj(e) for e in s_eps],
                        }
                    )
                elif 2 <= len(qualifying_gt40) <= MIN_SERIES_COUNT:
                    ch_stats["track3_medium"] += 1
                    candidates.append(
                        {
                            "surah_number": s_num,
                            "surah_name": SURAH_BY_NUM[s_num],
                            "channel_priority": ch["priority"],
                            "source_channel": ch["name"],
                            "source_channel_url": ch["url"],
                            "track": "track_3_medium_2to10",
                            "playlist_id": pl["playlist_id"],
                            "playlist_title": pl_title,
                            "playlist_url": pl["playlist_url"],
                            "episode_count": len(s_eps),
                            "qualifying_gt40m_count": len(qualifying_gt40),
                            "total_duration_seconds": total_dur,
                            "episodes": [make_episode_obj(e) for e in s_eps],
                        }
                    )
                elif len(s_eps) == 1 and len(qualifying_gt60) == 1:
                    ch_stats["track2_standalone"] += 1
                    candidates.append(
                        {
                            "surah_number": s_num,
                            "surah_name": SURAH_BY_NUM[s_num],
                            "channel_priority": ch["priority"],
                            "source_channel": ch["name"],
                            "source_channel_url": ch["url"],
                            "track": "track_2_standalone_gt60m",
                            "playlist_id": pl["playlist_id"],
                            "playlist_title": f"{pl_title} — {s_eps[0]['title']}",
                            "playlist_url": s_eps[0]["url"],
                            "episode_count": 1,
                            "qualifying_gt40m_count": 1,
                            "total_duration_seconds": int(s_eps[0].get("duration") or 0),
                            "episodes": [make_episode_obj(s_eps[0])],
                        }
                    )
                elif s_num >= SHORT_JUZ_AMMA_START and qualifying_short:
                    ch_stats["track4_short_juz_amma"] += 1
                    candidates.append(
                        {
                            "surah_number": s_num,
                            "surah_name": SURAH_BY_NUM[s_num],
                            "channel_priority": ch["priority"],
                            "source_channel": ch["name"],
                            "source_channel_url": ch["url"],
                            "track": "track_4_short_juz_amma",
                            "playlist_id": pl["playlist_id"],
                            "playlist_title": f"{pl_title} — {qualifying_short[0]['title']}" if len(qualifying_short) == 1 else pl_title,
                            "playlist_url": qualifying_short[0]["url"] if len(qualifying_short) == 1 else pl["playlist_url"],
                            "episode_count": len(qualifying_short),
                            "qualifying_gt40m_count": len(qualifying_gt40),
                            "total_duration_seconds": sum(int(e.get("duration") or 0) for e in qualifying_short),
                            "episodes": [make_episode_obj(e) for e in qualifying_short],
                        }
                    )

        # --- 2. Process /videos + /streams ---
        channel_vid_by_surah: dict[int, list[dict]] = defaultdict(list)
        for v in all_videos:
            title = v.get("title") or ""
            dur = v.get("duration") or 0
            if dur < MIN_SHORT_JUZ_AMMA_SEC:
                continue
            if is_excluded(title) or not is_tadabbur_context(title):
                continue
            surahs = detect_surahs(title)
            max_s = 3 if surahs and all(s >= 90 for s in surahs) else 2
            if not (1 <= len(surahs) <= max_s):
                continue

            if dur > MIN_STANDALONE_SEC:
                ch_stats["track2_standalone"] += 1
                for s_num in surahs:
                    candidates.append(
                        {
                            "surah_number": s_num,
                            "surah_name": SURAH_BY_NUM[s_num],
                            "channel_priority": ch["priority"],
                            "source_channel": ch["name"],
                            "source_channel_url": ch["url"],
                            "track": "track_2_standalone_gt60m",
                            "playlist_id": None,
                            "playlist_title": None,
                            "playlist_url": None,
                            "episode_count": 1,
                            "qualifying_gt40m_count": 1,
                            "total_duration_seconds": int(dur),
                            "episodes": [make_episode_obj(v)],
                        }
                    )
            else:
                for s_num in surahs:
                    if s_num >= SHORT_JUZ_AMMA_START:
                        ch_stats["track4_short_juz_amma"] += 1
                        candidates.append(
                            {
                                "surah_number": s_num,
                                "surah_name": SURAH_BY_NUM[s_num],
                                "channel_priority": ch["priority"],
                                "source_channel": ch["name"],
                                "source_channel_url": ch["url"],
                                "track": "track_4_short_juz_amma",
                                "playlist_id": None,
                                "playlist_title": None,
                                "playlist_url": None,
                                "episode_count": 1,
                                "qualifying_gt40m_count": 1 if dur > MIN_SERIES_EPISODE_SEC else 0,
                                "total_duration_seconds": int(dur),
                                "episodes": [make_episode_obj(v)],
                            }
                        )

            if dur > MIN_SERIES_EPISODE_SEC and v.get("video_id") not in seen_playlist_vids:
                for s_num in surahs:
                    channel_vid_by_surah[s_num].append(v)

        # Group un-playlisted Tadabbur videos/streams by Surah (sorted chronologically!)
        for s_num, vlist in channel_vid_by_surah.items():
            vlist_sorted = sort_episodes_chronologically(vlist)
            total_dur = sum(int(e.get("duration") or 0) for e in vlist_sorted)
            if len(vlist_sorted) > MIN_SERIES_COUNT:
                ch_stats["track1_series"] += 1
                candidates.append(
                    {
                        "surah_number": s_num,
                        "surah_name": SURAH_BY_NUM[s_num],
                        "channel_priority": ch["priority"],
                        "source_channel": ch["name"],
                        "source_channel_url": ch["url"],
                        "track": "track_1_playlist_gt10",
                        "playlist_id": None,
                        "playlist_title": f"Siri Tadabbur Surah {SURAH_BY_NUM[s_num]} ({ch['name']})",
                        "playlist_url": ch["url"] + "/streams" if slug == "suara_sunnah" else ch["url"] + "/videos",
                        "episode_count": len(vlist_sorted),
                        "qualifying_gt40m_count": len(vlist_sorted),
                        "total_duration_seconds": total_dur,
                        "episodes": [make_episode_obj(e) for e in vlist_sorted],
                    }
                )
            elif 2 <= len(vlist_sorted) <= MIN_SERIES_COUNT:
                ch_stats["track3_medium"] += 1
                candidates.append(
                    {
                        "surah_number": s_num,
                        "surah_name": SURAH_BY_NUM[s_num],
                        "channel_priority": ch["priority"],
                        "source_channel": ch["name"],
                        "source_channel_url": ch["url"],
                        "track": "track_3_medium_2to10",
                        "playlist_id": None,
                        "playlist_title": f"Siri Tadabbur Surah {SURAH_BY_NUM[s_num]} ({ch['name']})",
                        "playlist_url": ch["url"] + "/streams" if slug == "suara_sunnah" else ch["url"] + "/videos",
                        "episode_count": len(vlist_sorted),
                        "qualifying_gt40m_count": len(vlist_sorted),
                        "total_duration_seconds": total_dur,
                        "episodes": [make_episode_obj(e) for e in vlist_sorted],
                    }
                )

        stats[ch["name"]] = ch_stats

    return candidates, stats


def deduplicate(candidates: list[dict]) -> tuple[list[dict], list[dict]]:
    """Option 1A: Channel priority first, then Track 1 > Track 3 (medium series) > Track 2 (standalone), then longer duration."""
    sorted_cands = sorted(
        candidates,
        key=lambda c: (
            c["surah_number"],
            c["channel_priority"],
            TRACK_RANK[c["track"]],
            -c["total_duration_seconds"],
        ),
    )

    selected = {}
    skipped = []

    for c in sorted_cands:
        s_num = c["surah_number"]
        if s_num not in selected:
            selected[s_num] = c
        else:
            winner = selected[s_num]
            skipped.append(
                {
                    "surah_number": s_num,
                    "surah_name": c["surah_name"],
                    "skipped_channel": c["source_channel"],
                    "skipped_track": c["track"],
                    "skipped_title": c["playlist_title"] or c["episodes"][0]["title"],
                    "skipped_url": c["playlist_url"] or c["episodes"][0]["youtube_url"],
                    "kept_channel": winner["source_channel"],
                    "kept_track": winner["track"],
                    "reason": f"Duplicate Surah {s_num:03d} ({c['surah_name']}) already claimed by {winner['source_channel']}",
                }
            )

    catalog = [selected[k] for k in sorted(selected.keys())]
    return catalog, skipped


def write_outputs(catalog: list[dict], skipped: list[dict], stats: dict) -> None:
    CATALOG_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)

    catalog_json = json.dumps(catalog, ensure_ascii=False, indent=2)
    (CATALOG_DIR / "surah_catalog.json").write_text(catalog_json, encoding="utf-8")
    (WEB_DATA_DIR / "surah_catalog.json").write_text(catalog_json, encoding="utf-8")
    (REPORTS_DIR / "skipped_duplicates.json").write_text(
        json.dumps(skipped, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    covered_nums = {c["surah_number"] for c in catalog}
    missing_nums = [n for n in range(1, 115) if n not in covered_nums]

    by_channel = Counter(c["source_channel"] for c in catalog)
    by_track = Counter(c["track"] for c in catalog)
    total_episodes = sum(c["episode_count"] for c in catalog)
    total_seconds = sum(c["total_duration_seconds"] for c in catalog)

    lines = [
        "# Option B — Final Crawling & Extraction Report (With Suara Sunnah Streams + Medium Series Merged)",
        "",
        "**Deduplication Policy:** Option 1A — Fixed Channel Priority (`1. ProMedia Tajdid` → `2. Suara Sunnah` → `3. Firanda Andirja` → `4. Abu Anas Madani`)  ",
        "**Criteria:** Track 1 (`> 10` vids, `> 40m`) + Track 3 Medium Series (`2–10` vids, `> 40m`) + Track 2 Standalone (`> 60m`) | **Zero Duplicate Surahs**",
        "",
        "---",
        "",
        "## 1. Executive Summary",
        "",
        f"- **Unique Surahs Covered:** **{len(catalog)} / 114**",
        f"- **Total Qualifying Episodes:** **{total_episodes}** videos",
        f"- **Total Audio/Lecture Runtime:** **{fmt_duration(total_seconds)}**",
        f"- **By Track:** Series (`>10` vids, `>40m`): **{by_track['track_1_playlist_gt10']}** | Medium Series (`2–10` vids, `>40m`): **{by_track['track_3_medium_2to10']}** | Standalone (`>60m`): **{by_track['track_2_standalone_gt60m']}** | Short Juz Amma (`>=25m`): **{by_track['track_4_short_juz_amma']}**",
        f"- **By Channel Winner:** ProMedia Tajdid: **{by_channel['ProMedia Tajdid']}** | Suara Sunnah: **{by_channel['Suara Sunnah']}** | Firanda Andirja: **{by_channel['Firanda Andirja']}** | Abu Anas Madani: **{by_channel['Abu Anas Madani']}**",
        f"- **Duplicates Filtered Out:** **{len(skipped)}** (archived in `data/reports/skipped_duplicates.json`)",
        "",
        "### Crawl Volume by Channel",
        "",
        "| Channel | Relevant Playlists | `/videos` Scanned | `/streams` Scanned | Track 1 (`>10`, `>40m`) | Track 3 (`2–10`, `>40m`) | Track 2 (`>60m`) | Track 4 (Juz Amma `>=25m`) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for ch_name, s in stats.items():
        lines.append(
            f"| {ch_name} | {s['total_relevant_playlists']} | {s['total_videos_scanned']} | {s['total_streams_scanned']} | {s['track1_series']} | {s['track3_medium']} | {s['track2_standalone']} | {s['track4_short_juz_amma']} |"
        )

    lines += [
        "",
        "---",
        "",
        "## 2. Selected Canonical Catalog (No Duplicates)",
        "",
        "| # | Surah | Winning Channel | Track | Episodes (`>40m`) | Total Duration | Title / Link |",
        "| :---: | :--- | :--- | :--- | :---: | :---: | :--- |",
    ]
    track_names = {
        "track_1_playlist_gt10": "Series (>10)",
        "track_3_medium_2to10": "Medium (2–10)",
        "track_2_standalone_gt60m": "Standalone (>1h)",
        "track_4_short_juz_amma": "Juz Amma (≥25m)",
    }
    for c in catalog:
        title = c["playlist_title"] or c["episodes"][0]["title"]
        url = c["playlist_url"] or c["episodes"][0]["youtube_url"]
        ep_lbl = f"{c['episode_count']} ({c['qualifying_gt40m_count']})"
        safe_title = title.replace("|", "-")
        lines.append(
            f"| {c['surah_number']:03d} | **{c['surah_name']}** | {c['source_channel']} | {track_names[c['track']]} | {ep_lbl} | {fmt_duration(c['total_duration_seconds'])} | [{safe_title}]({url}) |"
        )

    lines += [
        "",
        "---",
        "",
        f"## 3. Missing Surahs ({len(missing_nums)} / 114 Remaining)",
        "",
        ", ".join(f"`{n:03d} {SURAH_BY_NUM[n]}`" for n in missing_nums) if missing_nums else "None — all 114 Surahs covered!",
        "",
    ]

    report_path = REPORTS_DIR / "extraction_results.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Report written to {report_path}")
    print(f"Catalog written to {CATALOG_DIR / 'surah_catalog.json'} & {WEB_DATA_DIR / 'surah_catalog.json'}")
    print(f"Unique Surahs: {len(catalog)} / 114 | Episodes: {total_episodes} | Runtime: {fmt_duration(total_seconds)}")
    print(f"By channel: {dict(by_channel)}")
    print(f"Skipped duplicates: {len(skipped)}")


def main() -> None:
    candidates, stats = collect_candidates()
    catalog, skipped = deduplicate(candidates)
    write_outputs(catalog, skipped, stats)


if __name__ == "__main__":
    main()
