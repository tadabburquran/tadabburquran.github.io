# Tadabbur Audio & Summary Hub — Master Plan & `agentodo.md`

> **Mission:** Build a dedicated, distraction-free **Sunni Tadabbur** audio collection and GitHub-hosted web app with structured summaries and synced transcripts — designed for **deaf/hard-of-hearing users (OKU Pendengaran)** and **busy Muslims** who want authentic Quranic reflections without YouTube algorithm noise.

---

## 0. Critical Strategy & Architecture Check (Read Before Uploading)

Before downloading and re-uploading videos to YouTube, consider these **YouTube Studio & Copyright realities** that can make or break the project:

1. **YouTube does not accept raw audio files.** Every upload must be a video container (`.mp4`/`.mkv` with a static image or waveform visual).
2. **Content ID & "Reused Content" Risk:** Even with permission from channels like *ProMedia Tajdid* or *Suara Sunnah*, YouTube's automated Content ID system or "Reused Content" policy can flag/strike/throttle re-uploaded audio unless the original channel explicitly **whitelists your channel** or you transform the presentation significantly (e.g., visual captions + structured chapters).
3. **Mobile Background Play Limitation:** Standard YouTube embeds inside a web app **cannot play audio with the phone screen turned off** (YouTube restricts background play to YouTube Premium / YouTube Music).

### Recommended Architecture Options

| Option | How It Works | Pros | Cons |
| :--- | :--- | :--- | :--- |
| **Option A: YouTube Podcasts + Web App (Your Current Plan, Upgraded)** | Convert to lightweight video + upload to your YouTube channel **marked as a Podcast** in YouTube Studio, then embed/link in your GitHub web app. | Free hosting; appears on **YouTube Music** (true audio-only + background play!); auto-captions; unified branding. | Requires written permission + Content ID whitelist; YouTube API upload quota limits (~6/day default). |
| **Option B: Embed Original YouTube Videos + Add Value Layer (Lowest Risk)** | Do **not** re-upload. Embed original *ProMedia Tajdid / Suara Sunnah* videos directly in your app, and add your own **Tadabbur-only curation, Surah/Ayah index, chapters, and summaries**. | Zero copyright risk; original channels keep views & ad revenue (much easier to get "YES"); faster to launch 500+ episodes. | Relies on original videos staying online; no audio-only background play on mobile web. |
| **Option C: Hybrid — Audio on Cloudflare R2 / Archive.org + YouTube Podcasts (Best UX)** | With permission, host compressed `.mp3`/`.opus` on **Internet Archive (`archive.org`)** or **Cloudflare R2** (10 GB free, \$0 egress) for native HTML5 `<audio>` in your GitHub app (supports background play, 1.5x/2x speed, offline PWA), *and* mirror to YouTube Podcasts for discovery. | True audio-only app experience; works with screen locked; zero ads; full control; YouTube still acts as a growth funnel. | Slightly more storage setup (still \$0/month). |

> **Expert Recommendation:** Start with **Option C** (or **Option B** for channels that haven't replied yet, upgrading them to **Option C/A** once written permission is granted).

---

## 1. Phase 0 — Legal, Adab & Permissions (Amanah First)

- [ ] **Create a Channel Permission Tracker** (`docs/permissions.csv` or private spreadsheet):
  - Columns: `Channel Name`, `Contact (Email/WhatsApp/IG)`, `Date Contacted`, `Status (Pending/Approved/Denied)`, `Conditions (Embed only / Re-upload audio / Whitelisted)`, `Proof Link`.
- [ ] **Target Initial Partner List:**
  - ProMedia Tajdid
  - Suara Sunnah
  - *(Add other trusted Sunni tadabbur channels/ustaz as you expand)*
- [ ] **Draft & Send Permission Request Template** (Malay + English):
  - Clearly state the project is **non-profit, ad-free (or dakwah-focused), and built for accessibility (deaf community & busy listeners)**.
  - Promise prominent credit, direct links back to their original video & channel, and a **24–48 hour takedown guarantee** if they ever change their mind.
  - Ask explicitly: *"May we extract audio + generate text summaries/transcripts for our web app and YouTube Podcast, and if yes, can you whitelist our channel from Content ID?"*
- [ ] **Standardize Attribution & Disclaimer Block** (use on every YouTube description AND every web app episode page):
  ```text
  📌 PENAFIAN & SUMBER ASAL (ATTRIBUTION & DISCLAIMER)
  Audio ini adalah petikan kuliah tadabbur daripada [Nama Saluran Asal, cth: ProMedia Tajdid].
  Penceramah: [Nama Ustaz / Dr.]
  Video Asal: [URL Video Asal]
  Saluran Rasmi: [URL Saluran Asal]
  Diterbitkan semula dalam format audio + ringkasan teks dengan keizinan untuk tujuan dakwah,
  kemudahan golongan pekak/OKU pendengaran, dan pendengar yang sibuk.
  Segala hak cipta kekal milik saluran asal.
  ```

---

## 2. Phase 1 — Automated Media, Transcription & Summary Pipeline

Build a local Python/Node CLI pipeline in `/scripts` so adding a new Tadabbur takes minutes instead of hours.

- [ ] **Step 1.1: Download & Audio Normalization (`yt-dlp` + `ffmpeg`)**
  - Download best audio stream (`yt-dlp -x --audio-format mp3`).
  - Normalize loudness to **-14 LUFS** (YouTube/Podcast standard) and apply subtle noise reduction / voice EQ (`highpass=f=80, loudnorm=I=-14:TP=-1.5:LRA=11`) so lectures recorded in mosques sound crisp on headphones.
  - Export lightweight web audio (`.opus` or 64–96 kbps mono `.mp3` — ~25–35 MB per hour).
- [ ] **Step 1.2: Audio-to-Video Packaging (for YouTube Uploads)**
  - Generate a clean, consistent 1080p/720p visual card (Surah name, Ayah range, Speaker name, Source channel logo/credit, subtle audio waveform or static background).
  - Encode at low frame rate (e.g., 1 fps static or 15 fps subtle waveform) with **AAC 192 kbps** audio so rendering is 10x faster and upload files stay small.
- [ ] **Step 1.3: Transcription (Deaf Accessibility + SEO Goldmine)**
  - Use **Whisper (`faster-whisper` large-v3)** or **Gemini API audio understanding** (especially strong at Malay/Indonesian + Arabic Quranic code-switching).
  - Output timestamped **`.vtt` / `.srt`** subtitle files.
  - Upload `.srt` directly to YouTube Studio (never rely solely on YouTube auto-captions for Arabic/Malay mixes).
- [ ] **Step 1.4: Structured Summary Generation (Busy & Deaf Users)**
  - Generate a standardized JSON/Markdown summary per episode containing:
    1. **30-Second TL;DR** (3 crisp bullet points).
    2. **Ayat Dibincangkan** (Arabic Uthmani text + verified Malay/English translation).
    3. **Pengajaran Utama (Key Tadabbur Takeaways)** with clear subheadings & timestamps.
    4. **Amalan & Refleksi (Actionable Takeaway)** — 1–2 practical habits to apply today.
    5. **Glosari Istilah** (brief explanation of Arabic terms mentioned, helpful for beginners & deaf readers).
  - *Quality Rule:* Add a `verified: false` flag in metadata until a human reviews Quranic verse numbers and sensitive fiqh/aqidah points (never publish unverified AI Quran quotes!).

---

## 3. Phase 2 — YouTube & YouTube Studio Growth Setup

- [ ] **Channel Positioning & Branding:**
  - Clear name & handle (e.g., `Tadabbur Audio Archive`, `Tadabbur Ringkas`).
  - Banner & About page clearly stating: *"Curated Sunni Tadabbur Audio + Summaries for Deaf & Busy Muslims — with Source Attribution."*
- [ ] **Enable YouTube Podcasts (Game Changer):**
  - Organize Surah/Series playlists as **Official Podcasts** in YouTube Studio so they automatically distribute to **YouTube Music** (enabling audio-only mode and background play).
- [ ] **SEO-Optimized Naming Convention:**
  - Format: `[Surah 018: Al-Kahfi | Ayat 1–10] Pengajaran Ashabul Kahfi | Dr. Rozaimi (Audio & Ringkasan)`
  - Include **YouTube Chapters (`00:00`, `03:15`, ...)** in every description — Google Search indexes chapters directly.
- [ ] **Playlist Architecture (The "Quran Index" on YouTube):**
  - By **Surah** (001 Al-Fatihah → 114 An-Nas)
  - By **Speaker (Penceramah)**
  - By **Duration** (*"Tadabbur Pantas < 15 Minit"* for commuters)
  - By **Source Channel** (*ProMedia Tajdid Collection*, *Suara Sunnah Collection*)
- [ ] **Thumbnail System (Template-Driven):**
  - High-contrast, clean typography readable on small mobile screens.
  - Visual badges: `AUDIO ONLY`, `ADA SARIKATA (CC)`, `RINGKASAN TEKS`, Surah number + Speaker name.
- [ ] **Upload Automation & Quotas:**
  - Note: YouTube Data API v3 default quota (10,000 units/day) allows ~6 video uploads/day (`videos.insert` = 1,600 units). Plan for steady daily scheduling (which YouTube's algorithm actually prefers over dumping 200 videos in one day!).

---

## 4. Phase 3 — GitHub-Hosted Web App Architecture

Host 100% free on **GitHub Pages** (custom domain optional, e.g., `tadabbur.my` or `username.github.io/tadabbur`).

- [ ] **Tech Stack Recommendation:**
  - **Framework:** **Astro** (best for content-heavy static sites, blazing fast, built-in SEO, zero JS by default) or **Vite + React + Tailwind CSS**.
  - **Data Storage (Zero Database Cost):** Structured `/data/episodes/*.json` + `/data/surahs.json` + `/public/transcripts/*.vtt` stored in Git.
  - **Instant Client-Side Search:** **Pagefind** (static search index generated at build time via GitHub Actions — searches titles, speakers, Surah names, AND full transcripts with near-zero bandwidth!).
  - **Deployment:** Automated **GitHub Actions** workflow on push to `main` → validate JSON schema → build static site → build Pagefind index → deploy to GitHub Pages.
- [ ] **Core Pages & Features:**
  - **Home / Quran Grid:** Visual 114-Surah index showing how many Tadabbur episodes exist per Surah (greyed out if 0, highlighted with count if available).
  - **Filter Bar:** Filter by **Speaker**, **Source Channel**, **Duration** (`< 10m`, `10–30m`, `30m+`), **Has Summary**, **Has Synced Transcript**.
  - **Episode Page (The Hero Experience):**
    - Sticky audio/YouTube player at the bottom (persists while reading!).
    - Playback speed controls (`1x`, `1.25x`, `1.5x`, `2x`), ±15s skip, sleep timer, and `localStorage` resume position.
    - **Tabbed Reading View:** `Ringkasan (Busy Mode)` | `Transkrip Penuh (Deaf Mode)` | `Ayat & Terjemahan`.
    - **Clickable Synced Transcript:** Clicking any sentence jumps the audio directly to that timestamp; active sentence highlights as audio plays.
    - Prominent **Source Attribution Box** linking back to the original YouTube video/channel.
  - **PWA (Progressive Web App):**
    - Add `manifest.json` + Service Worker so users can "Install App" on Android/iOS home screens and read cached summaries offline on flights/commutes.

---

## 5. Phase 4 — Accessibility & Inclusive UX (Deaf & Busy First)

- [ ] **Deaf / Hard-of-Hearing (OKU Pendengaran) Standards:**
  - Never hide the transcript behind a tiny link — make **"Baca Ringkasan / Transkrip"** a primary first-class view.
  - Include non-speech cues in transcripts where helpful (e.g., `[Bacaan Ayat Al-Quran]`, `[Doa]`).
  - Provide **Reader Controls**: Font size toggle (`A-` / `A+`), line spacing toggle, High-Contrast / Dark Mode, and clean Arabic font (`Amiri` or `Scheherazade New`).
- [ ] **Busy People UX:**
  - Show **"Masa Bacaan: 2 min"** vs **"Masa Audio: 42 min"** badges on every card.
  - Add a **"Daily 3-Minute Tadabbur"** randomizer/featured card on the homepage.
  - Bookmark / "Save for Later" list stored locally in browser (`localStorage`, no login required).

---

## 6. Phase 5 — Growth Engineering & Marketing Engine

- [ ] **Programmatic SEO (pSEO):**
  - Clean, human-readable URLs: `/surah/18-al-kahfi/ayat-1-10-dr-rozaimi`.
  - Auto-generate unique `<meta>` descriptions, OpenGraph preview images, `sitemap.xml`, and JSON-LD (`PodcastEpisode` + `Article`) for every episode.
  - Target high-intent search queries: *"tadabbur surah [X] ringkasan"*, *"audio tadabbur [nama ustaz]"*, *"pengajaran surah [X]"*.
- [ ] **Viral Sharing Loop ("Kad Tadabbur"):**
  - Build a 1-click **"Kongsi Kad Ringkasan"** button on every episode that generates a clean 9:16 or 1:1 image card (key quote + Surah ref + speaker credit + app URL) ready for **WhatsApp Status, Telegram, and Instagram Stories**.
- [ ] **Distribution Channels:**
  - **Telegram / WhatsApp Channel:** Auto-post 1 Tadabbur/day (Audio link + 3-bullet summary + link to full page).
  - **YouTube Shorts / TikTok / Reels:** Clip 45–60 second high-impact moments with large burned-in captions (accessible to deaf viewers too) → CTA: *"Dengar penuh & baca ringkasan di link bio."*
  - **Seasonal Spikes:** Prepare curated collections ahead of **Ramadan (30 Juzuk Tadabbur)**, **Jumaat (Surah Al-Kahfi)**, and **10 Awal Zulhijjah**.
- [ ] **Community Crowdsourcing (Scale Without Burnout):**
  - Add a **"Cadang Video Tadabbur"** and **"Lapor Ralat Transkrip / Ayat"** button (links to pre-filled GitHub Issue template or simple form) so volunteers can help verify Arabic verses and summaries.
- [ ] **Privacy-First Analytics:**
  - Integrate **Cloudflare Web Analytics** or **GoatCounter** (free, lightweight, no invasive trackers) to measure: most-searched Surahs, summary vs. audio usage, and referral sources.

---

## 7. Immediate Next Steps (MVP Sprint — Week 1)

1. [ ] **Decide Architecture:** Choose **Option A**, **Option B**, or **Option C** from Section 0.
2. [ ] **Send First 3 Permission Messages** (ProMedia Tajdid, Suara Sunnah, +1 more).
3. [ ] **Define JSON Schema** (`schema/episode.schema.json`) for episodes, surahs, speakers, and summaries.
4. [ ] **Build Pipeline Script v1** (`/scripts/process_episode.py`) to test end-to-end on **1 approved video**: download → normalize audio → transcribe `.vtt` → draft structured summary → validate.
5. [ ] **Scaffold GitHub Pages Web App** (Astro + Tailwind + Pagefind + sticky player + Surah grid) with 3–5 sample episodes.
6. [ ] **Deploy MVP** to GitHub Pages and test on mobile (both audio playback and deaf-friendly reading view).
