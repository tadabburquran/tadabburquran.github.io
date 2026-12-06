# Option B — YouTube Crawling, Filtering & Extraction Blueprint Report

**Project:** Sunni Tadabbur Web App (GitHub Pages — Option B: Direct Embed + Summaries)  
**Target Channels:** ProMedia Tajdid, Suara Sunnah, Firanda Andirja  
**Mode:** Metadata-only crawl (no video downloads, no re-uploads, zero copyright strike risk)

---

## 1. Verified Target Channels

| Priority (Default) | Channel Name | Official YouTube Handle / URL | Language / Region | Primary Tadabbur Format |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **ProMedia Tajdid** | `https://www.youtube.com/@PROmediaTAJDIDofficial` | Malay (MY) | Tafsir/Tadabbur series & standalone surah lectures |
| **2** | **Suara Sunnah** | `https://www.youtube.com/@suarasunnah` | Malay (MY) | Structured Tafsir/Tadabbur playlists & kuliyyah |
| **3** | **Firanda Andirja** | `https://www.youtube.com/@FirandaAndirjaOfficial` | Indonesian (ID) | Extensive *Tafsir Surat* & *Tafsir Juz* playlists |

> **Why Option B works cleanly here:** We only extract **public metadata** (video IDs, titles, durations, playlist structure, upload dates, and later captions/transcripts for summaries). Users watch/listen via YouTube's official embed, so the original channels retain 100% of their views and attribution.

---

## 2. Formalized Inclusion & Deduplication Rules

Every crawled playlist and video will pass through a 3-stage deterministic filter:

### Stage A — Tadabbur / Tafsir Relevance Filter
A playlist or video is considered a candidate only if its title/playlist matches:
- Tadabbur/Tafsir keywords: `tadabbur`, `tadabur`, `tafsir`, `tafseer`, `kupasan surah`, `bedah surah`, `kajian surat`, `surah`, `surat`, `juz`, `juzuk`.
- Mapped to a canonical **Surah ID (`1`–`114`)** using a Malay/Indonesian/Arabic spelling normalizer (e.g., `Al-Baqarah` / `Albaqarah` / `Al Baqarah` → `002`, `Al-Waqi'ah` / `Waqiah` → `056`, `Al-Kahfi` / `Al-Kahf` → `018`, `Yasin` / `Yaasiin` → `036`).
- Explicitly excludes non-Tadabbur content (Fiqh, Sirah, Akidah, Shorts, Clips, Announcements, Q&A-only videos).

### Stage B — Duration & Volume Criteria
A candidate passes if it satisfies **either** Track 1 or Track 2:

| Track | Use Case | Exact Rule | Example |
| :--- | :--- | :--- | :--- |
| **Track 1: Series / Playlist** | Long & medium Surahs covered across multiple sessions | Playlist has **`> 10` qualifying videos**, where episodes are **`> 40 minutes` (`> 2,400 sec`)** | *Tafsir Surah Al-Baqarah* (35 videos, 45–75 mins each) |
| **Track 2: Standalone Surah** | Single-session complete Surah lectures | **1 video** dedicated to a single Surah with duration **`> 60 minutes` (`> 3,600 sec`)** | *Tadabbur Surah Al-Waqiah* (1 video, 1 hr 15 mins) |

### Stage C — Strict Surah-Level Deduplication (`1 Surah = 1 Source`)
- Each of the **114 Surahs** can only be assigned **once** in the final catalog.
- Example: If **Surah Al-Ikhlas (`112`)** is already selected from **ProMedia Tajdid**, any Surah Al-Ikhlas playlist or video from **Suara Sunnah** or **Firanda Andirja** is **excluded** from the active catalog.
- Excluded duplicates are **not lost** — they are saved to `data/reports/skipped_duplicates.json` as a fallback archive (useful if an original YouTube video is ever removed later).

---

## 3. Step-by-Step Crawling & Extraction Pipeline

We will use **`yt-dlp` (metadata-only mode)** via Python — this requires **no YouTube Data API key**, avoids the 10,000-unit daily API quota limit, and downloads **zero video/audio bytes**.

```text
[YouTube Channels]
       │
       ▼  Step 1–2: Fast Metadata Crawl (yt-dlp --flat-playlist)
[data/raw/*.jsonl]  (All playlists + standalone videos > 40 mins)
       │
       ▼  Step 3: 114-Surah Canonical Mapper & Classifier
[data/staged/candidates.json]
       │
       ▼  Step 4: Criteria Filter (Track 1: >10 vids & >40m | Track 2: 1 vid >60m)
[data/staged/qualified.json]
       │
       ▼  Step 5: Cross-Channel Deduplicator (1 Surah = 1 Channel)
[data/catalog/surah_catalog.json]  +  [data/reports/skipped_duplicates.json]
       │
       ▼  Step 6: Coverage Report (114 Surahs Matrix)
[data/reports/coverage_report.md]  ──► Ready for Transcript/Summary Phase & Web App
```

### Detailed Steps

1. **Step 1 — Tooling & Workspace Setup**
   - Install `yt-dlp` in a local Python virtual environment (`.venv`) and create `/scripts` and `/data/{raw,staged,catalog,reports}`.
   - Create `data/surahs_114.json` containing all 114 Surahs with canonical ID, Arabic name, Malay/Indonesian/English aliases, and regex patterns.
2. **Step 2 — Raw Metadata Crawl (`scripts/01_crawl_channels.py`)**
   - For each of the 3 channels:
     - Fetch all playlists from `/playlists` (`--flat-playlist --dump-json`).
     - For playlists that look Tadabbur/Surah-related (or have > 10 videos), fetch the full episode list (`video_id`, `title`, `duration`, `upload_date`, `url`).
     - Fetch standalone `/videos` metadata filtered at crawl-time for `duration > 3600` (1 hour+) to capture Track 2 single-Surah lectures cleanly and quickly.
   - Respectful rate limiting (`--sleep-requests 1`) so YouTube never throttles or blocks the crawl.
3. **Step 3 — Surah Mapping & Tadabbur Classification (`scripts/02_classify_surahs.py`)**
   - Match each playlist and standalone video to a canonical Surah `001`–`114`.
   - Flag ambiguous titles (e.g., *"Tafsir Ayat Pilihan"* or *"Tadabbur Surah Al-Falaq & An-Nas"*) into `needs_review.json` so nothing gets misclassified silently.
4. **Step 4 — Rule Filtering (`scripts/03_filter_criteria.py`)**
   - Apply **Track 1** (`playlist_count > 10` & `duration > 40m`) and **Track 2** (`standalone_surah` & `duration > 60m`).
   - Output stats: total crawled → Tadabbur candidates → passed Track 1 → passed Track 2 → rejected (with reason).
5. **Step 5 — Surah Deduplication (`scripts/04_deduplicate.py`)**
   - Resolve collisions across ProMedia Tajdid, Suara Sunnah, and Firanda Andirja using the agreed priority rule.
   - Generate `data/catalog/surah_catalog.json` and `data/reports/skipped_duplicates.json`.
6. **Step 6 — Audit & 114-Surah Coverage Report (`scripts/05_generate_report.py`)**
   - Produce a human-readable Markdown table showing:
     - All **114 Surahs**, which channel won each Surah, Track type (`Playlist` vs `Standalone >1h`), episode count, total duration, and direct YouTube links.
     - **Gap List:** Which Surahs are still missing across all 3 channels (so you know what to source next).

---

## 4. Proposed Output Schema (`surah_catalog.json`)

```json
{
  "surah_number": 56,
  "surah_name": "Al-Waqi'ah",
  "source_channel": "ProMedia Tajdid",
  "source_channel_url": "https://www.youtube.com/@PROmediaTAJDIDofficial",
  "match_type": "standalone_gt_60m",
  "playlist_id": null,
  "playlist_title": null,
  "episode_count": 1,
  "total_duration_minutes": 74,
  "episodes": [
    {
      "video_id": "EXAMPLE_ID",
      "title": "Tadabbur Surah Al-Waqiah...",
      "duration_seconds": 4440,
      "youtube_url": "https://www.youtube.com/watch?v=EXAMPLE_ID",
      "embed_url": "https://www.youtube-nocookie.com/embed/EXAMPLE_ID",
      "upload_date": "2024-03-15",
      "summary_status": "pending",
      "transcript_status": "pending"
    }
  ]
}
```

---

## 5. Four Quick Decisions Needed Before Running the Crawler

Before I write and run the crawler scripts, please confirm how you want to handle these 4 edge cases:

1. **Deduplication Priority Rule (When 2+ channels have the same Surah):**
   - **Option 1A (Recommended — Fixed Channel Priority):** `1. ProMedia Tajdid` → `2. Suara Sunnah` → `3. Firanda Andirja` (Malay channels win first, Indonesian fills gaps).
   - **Option 1B (Completeness Wins):** Whichever channel has a full `> 10` video playlist beats a 1-hour standalone video; ties broken by channel order.
2. **Medium Surahs (`2` to `10` videos, each `> 40 mins`):**
   - For example, what if Surah Yasin or Surah Al-Mulk has **5 videos × 55 mins** (4.5 hours total)?
   - **Option 2A (Strict):** Reject it — strictly enforce *either* `> 10 videos` *or* `1 video > 60 mins`.
   - **Option 2B (Flexible — Recommended):** Also allow `2–10` video Surah playlists if every video is `> 40 mins` (so medium Surahs like Yasin, Al-Mulk, Ar-Rahman aren't accidentally dropped).
3. **Short Episodes Inside a `> 10` Video Playlist:**
   - If a 20-video Surah Al-Baqarah playlist has 18 videos `> 40 mins` and 2 videos around 30–35 mins:
   - **Option 3A (Keep Series Complete — Recommended):** Keep the whole playlist intact (as long as `> 10` videos are `> 40 mins`) so listeners don't miss Ayat in the middle.
   - **Option 3B (Strict Episode Filter):** Drop individual episodes `< 40 mins` even inside a qualifying playlist.
4. **Multi-Surah Short Lectures (Juz Amma):**
   - If a single `> 60 min` video covers 2 short Surahs together (e.g., *Tafsir Surah Al-Falaq & An-Nas*), should we include it and link it to both Surahs, or strictly require 1 Surah per video?

---

*Once you confirm these 4 choices (or just say "use recommended defaults"), I will build the crawler scripts, run the metadata crawl on all 3 channels, and generate the live 114-Surah extraction & deduplication report.*
