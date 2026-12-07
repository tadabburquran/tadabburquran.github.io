/**
 * Tadabbur Hub — Client-side 114-Surah Directory, Option B YouTube Embed Workspace,
 * and Deaf/Busy Reader Panel.
 */

const state = {
  surahsMeta: [],
  catalogBySurah: new Map(),
  summariesIndex: { transcripts: [], summaries: [] },
  bookmarks: new Set(JSON.parse(localStorage.getItem("tadabbur_bookmarks") || "[]")),
  bookmarksOnly: false,
  readerScale: Number(localStorage.getItem("tadabbur_reader_scale") || "1"),
  activeEntry: null,
  activeEpisodeIndex: 0,
};

const els = {
  grid: document.getElementById("surah-grid"),
  resultsMeta: document.getElementById("results-meta"),
  coverageSummary: document.getElementById("coverage-summary"),
  search: document.getElementById("search-input"),
  filterStatus: document.getElementById("filter-status"),
  filterChannel: document.getElementById("filter-channel"),
  filterTrack: document.getElementById("filter-track"),
  btnRandom: document.getElementById("btn-random"),
  btnBookmarks: document.getElementById("btn-bookmarks"),
  bookmarkCount: document.getElementById("bookmark-count"),
  btnTheme: document.getElementById("btn-theme"),
  dialog: document.getElementById("study-dialog"),
  dialogNum: document.getElementById("dialog-surah-num"),
  dialogTitle: document.getElementById("dialog-surah-title"),
  dialogSub: document.getElementById("dialog-surah-sub"),
  btnSaveSurah: document.getElementById("btn-save-surah"),
  btnShareSurah: document.getElementById("btn-share-surah"),
  btnCloseDialog: document.getElementById("btn-close-dialog"),
  playerStage: document.getElementById("player-stage"),
  activeEpTitle: document.getElementById("active-episode-title"),
  activeEpDuration: document.getElementById("active-episode-duration"),
  activeEpYt: document.getElementById("active-episode-yt"),
  attributionText: document.getElementById("attribution-text"),
  episodeListWrap: document.getElementById("episode-list-wrap"),
  episodeListCount: document.getElementById("episode-list-count"),
  episodeList: document.getElementById("episode-list"),
  tabSummary: document.getElementById("tab-summary"),
  tabTranscript: document.getElementById("tab-transcript"),
  panelSummary: document.getElementById("panel-summary"),
  panelTranscript: document.getElementById("panel-transcript"),
  btnFontDec: document.getElementById("btn-font-dec"),
  btnFontInc: document.getElementById("btn-font-inc"),
};

function fmtDuration(seconds) {
  if (!seconds) return "0m";
  const s = Math.floor(seconds);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  return h > 0 ? `${h}j ${String(m).padStart(2, "0")}m` : `${m}m`;
}

function fmtTimestamp(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  if (h > 0) {
    return `${h}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
  }
  return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
}

function trackLabel(track) {
  if (track === "track_1_playlist_gt10") return "Siri panjang";
  if (track === "track_3_medium_2to10") return "Siri sederhana";
  if (track === "track_4_short_juz_amma") return "Juz Amma";
  return "Kuliah tunggal";
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("tadabbur_theme", theme);
  els.btnTheme.textContent = theme === "dark" ? "Mod Cerah" : "Mod Gelap";
}

function initTheme() {
  const saved = localStorage.getItem("tadabbur_theme");
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  applyTheme(saved || (prefersDark ? "dark" : "light"));
}

function applyReaderScale(scale) {
  state.readerScale = Math.min(1.4, Math.max(0.85, Number(scale.toFixed(2))));
  document.documentElement.style.setProperty("--reader-scale", String(state.readerScale));
  localStorage.setItem("tadabbur_reader_scale", String(state.readerScale));
}

function updateBookmarkUI() {
  els.bookmarkCount.textContent = String(state.bookmarks.size);
  localStorage.setItem("tadabbur_bookmarks", JSON.stringify([...state.bookmarks]));
  if (state.activeEntry) {
    const saved = state.bookmarks.has(state.activeEntry.surah_number);
    els.btnSaveSurah.setAttribute("aria-pressed", String(saved));
    els.btnSaveSurah.textContent = saved ? "Disimpan" : "Simpan";
  }
}

function renderGrid() {
  const q = els.search.value.trim().toLowerCase();
  const status = els.filterStatus.value;
  const channel = els.filterChannel.value;
  const track = els.filterTrack.value;

  const fragment = document.createDocumentFragment();
  let shown = 0;

  for (const meta of state.surahsMeta) {
    const entry = state.catalogBySurah.get(meta.number);
    const isCovered = Boolean(entry);

    if (state.bookmarksOnly && !state.bookmarks.has(meta.number)) continue;
    if (status === "covered" && !isCovered) continue;
    if (status === "missing" && isCovered) continue;
    if (channel !== "all" && (!entry || entry.source_channel !== channel)) continue;
    if (
      track !== "all" &&
      (!entry ||
        (track === "track_2_standalone_gt60m"
          ? entry.track !== "track_2_standalone_gt60m" && entry.track !== "track_4_short_juz_amma"
          : entry.track !== track))
    ) {
      continue;
    }

    if (q) {
      const hay = [
        String(meta.number),
        meta.name,
        meta.arabic,
        entry?.source_channel || "",
        entry?.playlist_title || "",
        ...(entry?.episodes || []).slice(0, 15).map((e) => e.title),
      ]
        .join(" ")
        .toLowerCase();
      if (!hay.includes(q)) continue;
    }

    shown += 1;
    const card = document.createElement("button");
    card.type = "button";
    card.role = "listitem";
    card.className = `surah-card${isCovered ? "" : " is-missing"}`;
    card.disabled = !isCovered;

    const hasReaderReady =
      isCovered && entry.episodes.some((e) => state.summariesIndex.summaries.includes(e.video_id));
    const numStr = String(meta.number).padStart(3, "0");
    card.innerHTML = `
      <div>
        <div class="card-top">
          <span class="surah-num">${numStr}</span>
          <span class="surah-arabic" lang="ar" dir="rtl">${meta.arabic}</span>
        </div>
        <h2 class="surah-name">${meta.name}</h2>
      </div>
      <div class="card-meta">
        ${
          isCovered
            ? `<span class="card-channel">${entry.source_channel}${hasReaderReady ? " · Ringkasan &amp; Transkrip" : ""}</span>
               <span>${entry.episode_count} episod · ${fmtDuration(entry.total_duration_seconds)} · ${trackLabel(entry.track)}</span>`
            : `<span>Belum tersedia dalam katalog</span>
               <span>${meta.ayahs} ayat</span>`
        }
      </div>
    `;

    if (isCovered) {
      card.addEventListener("click", () => openSurah(meta.number));
    }
    fragment.appendChild(card);
  }

  els.grid.replaceChildren(fragment);
  els.resultsMeta.textContent = `Memaparkan ${shown} daripada 114 surah`;
}

function renderYouTubeFacade(episode, startSeconds = 0, autoplay = false) {
  const embedSrc = `${episode.embed_url}?rel=0${startSeconds > 0 ? `&start=${startSeconds}` : ""}${autoplay ? "&autoplay=1" : ""}`;
  if (autoplay) {
    els.playerStage.innerHTML = `<iframe src="${embedSrc}" title="${episode.title.replace(/"/g, "&quot;")}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>`;
    return;
  }

  const thumb = `https://i.ytimg.com/vi/${episode.video_id}/hqdefault.jpg`;
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "yt-facade";
  btn.innerHTML = `
    <img src="${thumb}" alt="Lakaran video ${episode.title.replace(/"/g, "&quot;")}" loading="lazy">
    <span class="yt-play-btn">Mainkan Kuliah</span>
  `;
  btn.addEventListener("click", () => renderYouTubeFacade(episode, startSeconds, true));
  els.playerStage.replaceChildren(btn);
}

async function loadReaderContent(entry, episode) {
  const vid = episode.video_id;
  const hasSummary = state.summariesIndex.summaries.includes(vid);
  const hasTranscript = state.summariesIndex.transcripts.includes(vid);

  // Summary Panel (Busy Mode)
  if (hasSummary) {
    try {
      const res = await fetch(`./data/summaries/${vid}.json`);
      const sum = await res.json();
      const extraNotes = (sum.additional_notes || []).filter((t) => String(t || "").trim());
      els.panelSummary.innerHTML = `
        <h4>Ringkasan Pantas (${sum.reading_time_minutes || 2} minit bacaan)${sum.verified ? ' <span class="ep-badge">Disahkan</span>' : ""}</h4>
        <ul>${(sum.tldr || []).map((t) => `<li>${t}</li>`).join("")}</ul>
        <h4>Pengajaran Utama</h4>
        <ul>${(sum.key_takeaways || []).map((t) => `<li>${t}</li>`).join("")}</ul>
        <h4>Amalan dan Refleksi</h4>
        <ul>${(sum.actionable_reflections || []).map((t) => `<li>${t}</li>`).join("")}</ul>
        ${
          extraNotes.length
            ? `<h4>Nota Tambahan</h4><ul>${extraNotes.map((t) => `<li>${t}</li>`).join("")}</ul>`
            : ""
        }
      `;
    } catch {
      renderFallbackSummary(entry, episode);
    }
  } else {
    renderFallbackSummary(entry, episode);
  }

  // Transcript Panel (Deaf Mode)
  if (hasTranscript) {
    try {
      const res = await fetch(`./data/transcripts/${vid}.json`);
      const tr = await res.json();
      const frag = document.createDocumentFragment();
      for (const seg of tr.segments || []) {
        const row = document.createElement("button");
        row.type = "button";
        row.className = "transcript-line";
        row.innerHTML = `
          <span class="transcript-ts">${fmtTimestamp(seg.start)}</span>
          <span>${seg.text}</span>
        `;
        row.addEventListener("click", () => renderYouTubeFacade(episode, seg.start, true));
        frag.appendChild(row);
      }
      els.panelTranscript.replaceChildren(frag);
    } catch {
      renderFallbackTranscript(episode);
    }
  } else {
    renderFallbackTranscript(episode);
  }
}

function renderFallbackSummary(entry, episode) {
  const readyIdx = entry.episodes.findIndex((e) => state.summariesIndex.summaries.includes(e.video_id));
  const hasOtherSummary = readyIdx >= 0 && entry.episodes[readyIdx].video_id !== episode.video_id;
  els.panelSummary.innerHTML = `
    <div class="empty-state">
      <h4>Ringkasan episod ini sedang disusun</h4>
      <p>
        Kuliah <strong>${episode.title}</strong> (${fmtDuration(episode.duration_seconds)}) daripada
        <strong>${entry.source_channel}</strong> boleh ditonton terus pada pemain video di sebelah.
      </p>
      ${
        hasOtherSummary
          ? `<p>Ringkasan dan transkrip penuh tersedia untuk Episod ${readyIdx + 1} surah ini.</p>
             <button type="button" class="jump-summary-btn" id="btn-jump-ready-ep">
               Lihat Ringkasan &amp; Transkrip Episod ${readyIdx + 1}
             </button>`
          : `<p>Ringkasan teks dan transkrip berstempel masa akan dikemas kini tidak lama lagi.</p>`
      }
    </div>
  `;
  if (hasOtherSummary) {
    document.getElementById("btn-jump-ready-ep")?.addEventListener("click", () => selectEpisode(readyIdx));
  }
}

function renderFallbackTranscript(episode) {
  els.panelTranscript.innerHTML = `
    <div class="empty-state">
      <h4>Transkrip berstempel masa belum diekstrak</h4>
      <p>
        Transkrip teks untuk episod <strong>${episode.title}</strong> belum tersedia secara tempatan.
        Anda boleh mengaktifkan sari kata (CC) terus pada pemain YouTube sementara transkrip sedang diproses.
      </p>
    </div>
  `;
}

function selectEpisode(index) {
  const entry = state.activeEntry;
  if (!entry) return;
  state.activeEpisodeIndex = index;
  const ep = entry.episodes[index];
  localStorage.setItem(`tadabbur_last_ep_${entry.surah_number}`, String(index));

  els.activeEpTitle.textContent = ep.title;
  els.activeEpDuration.textContent = `Durasi: ${fmtDuration(ep.duration_seconds)}`;
  els.activeEpYt.href = ep.youtube_url;
  els.attributionText.textContent = `Video ini disiarkan terus daripada saluran rasmi ${entry.source_channel} melalui benaman YouTube. Hak cipta penuh kekal milik saluran asal.`;

  renderYouTubeFacade(ep, 0, false);
  loadReaderContent(entry, ep);

  // Highlight active episode in list
  const buttons = els.episodeList.querySelectorAll(".episode-item-btn");
  buttons.forEach((btn, i) => btn.classList.toggle("is-active", i === index));
}

function openSurah(surahNumber) {
  const entry = state.catalogBySurah.get(surahNumber);
  const meta = state.surahsMeta.find((m) => m.number === surahNumber);
  if (!entry || !meta) return;

  state.activeEntry = entry;
  els.dialogNum.textContent = String(surahNumber).padStart(3, "0");
  els.dialogTitle.textContent = `Surah ${meta.name} (${meta.arabic})`;
  els.dialogSub.textContent = `${entry.source_channel} · ${entry.episode_count} episod · ${fmtDuration(entry.total_duration_seconds)}`;

  updateBookmarkUI();

  // Render episode list
  els.episodeListCount.textContent = `${entry.episode_count} episod`;
  const frag = document.createDocumentFragment();
  entry.episodes.forEach((ep, idx) => {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "episode-item-btn";
    const epHasSummary = state.summariesIndex.summaries.includes(ep.video_id);
    btn.innerHTML = `
      <span>${idx + 1}. ${ep.title}</span>
      <span class="ep-meta-right">
        ${epHasSummary ? `<span class="ep-badge">Ringkasan</span>` : ""}
        <span class="meta-text">${fmtDuration(ep.duration_seconds)}</span>
      </span>
    `;
    btn.addEventListener("click", () => selectEpisode(idx));
    li.appendChild(btn);
    frag.appendChild(li);
  });
  els.episodeList.replaceChildren(frag);

  const savedIdx = Number(localStorage.getItem(`tadabbur_last_ep_${surahNumber}`) || "0");
  switchTab("summary");
  selectEpisode(savedIdx < entry.episodes.length ? savedIdx : 0);

  history.replaceState(null, "", `#surah-${surahNumber}`);
  if (!els.dialog.open) {
    els.dialog.showModal();
  }
  els.dialog.querySelector(".dialog-body")?.scrollTo({ top: 0 });
}

function switchTab(mode) {
  const isSummary = mode === "summary";
  els.tabSummary.setAttribute("aria-selected", String(isSummary));
  els.tabTranscript.setAttribute("aria-selected", String(!isSummary));
  els.panelSummary.hidden = !isSummary;
  els.panelTranscript.hidden = isSummary;
}

function bindEvents() {
  els.search.addEventListener("input", renderGrid);
  els.filterStatus.addEventListener("change", renderGrid);
  els.filterChannel.addEventListener("change", renderGrid);
  els.filterTrack.addEventListener("change", renderGrid);

  els.btnRandom?.addEventListener("click", () => {
    const covered = [...state.catalogBySurah.keys()];
    if (!covered.length) return;
    const pick = covered[Math.floor(Math.random() * covered.length)];
    openSurah(pick);
  });

  els.btnBookmarks.addEventListener("click", () => {
    state.bookmarksOnly = !state.bookmarksOnly;
    els.btnBookmarks.setAttribute("aria-pressed", String(state.bookmarksOnly));
    renderGrid();
  });

  els.btnTheme.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(next);
  });

  els.btnCloseDialog.addEventListener("click", () => els.dialog.close());
  els.dialog.addEventListener("click", (e) => {
    if (e.target === els.dialog) els.dialog.close();
  });
  els.dialog.addEventListener("close", () => {
    els.playerStage.replaceChildren();
    history.replaceState(null, "", window.location.pathname);
  });

  els.btnSaveSurah.addEventListener("click", () => {
    if (!state.activeEntry) return;
    const num = state.activeEntry.surah_number;
    if (state.bookmarks.has(num)) state.bookmarks.delete(num);
    else state.bookmarks.add(num);
    updateBookmarkUI();
    if (state.bookmarksOnly) renderGrid();
  });

  els.btnShareSurah.addEventListener("click", async () => {
    const shareUrl = window.location.href;
    const title = els.dialogTitle.textContent;
    if (navigator.share) {
      try {
        await navigator.share({ title, url: shareUrl });
        return;
      } catch {
        // Fallback to clipboard
      }
    }
    await navigator.clipboard?.writeText(shareUrl);
    els.btnShareSurah.textContent = "Pautan Disalin";
    setTimeout(() => (els.btnShareSurah.textContent = "Kongsi"), 1800);
  });

  els.tabSummary.addEventListener("click", () => switchTab("summary"));
  els.tabTranscript.addEventListener("click", () => switchTab("transcript"));
  els.btnFontDec.addEventListener("click", () => applyReaderScale(state.readerScale - 0.1));
  els.btnFontInc.addEventListener("click", () => applyReaderScale(state.readerScale + 0.1));
}

async function init() {
  initTheme();
  applyReaderScale(state.readerScale);
  bindEvents();

  const [metaRes, catRes, idxRes] = await Promise.all([
    fetch("./data/surahs_meta.json"),
    fetch("./data/surah_catalog.json"),
    fetch("./data/summaries_index.json").catch(() => null),
  ]);

  state.surahsMeta = await metaRes.json();
  const catalog = await catRes.json();
  if (idxRes && idxRes.ok) {
    state.summariesIndex = await idxRes.json();
  }

  let totalEpisodes = 0;
  let totalSeconds = 0;
  let surahsWithSummary = 0;
  for (const item of catalog) {
    state.catalogBySurah.set(item.surah_number, item);
    totalEpisodes += item.episode_count;
    totalSeconds += item.total_duration_seconds;
    if (item.episodes.some((e) => state.summariesIndex.summaries.includes(e.video_id))) {
      surahsWithSummary += 1;
    }
  }

  els.coverageSummary.innerHTML = `
    <strong>${catalog.length} / 114</strong> surah ·
    <strong>${surahsWithSummary} / 114</strong> ringkasan &amp; transkrip ·
    <strong>${totalEpisodes}</strong> episod ·
    <strong>${fmtDuration(totalSeconds)}</strong> jumlah kuliah
  `;

  updateBookmarkUI();
  renderGrid();

  // Deep link support (#surah-56)
  const hashMatch = window.location.hash.match(/^#surah-(\d+)$/);
  if (hashMatch) {
    openSurah(Number(hashMatch[1]));
  }
}

init();
