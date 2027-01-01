(() => {
  "use strict";

  const DATA = window.PLAYLIST_DATA;
  if (!DATA) {
    console.error("PLAYLIST_DATA 未加载");
    return;
  }

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  document.documentElement.classList.add("js");

  /* ---------- motion helpers ---------- */

  const reduceMotion = () =>
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const revealObserver =
    "IntersectionObserver" in window
      ? new IntersectionObserver(
          (entries) => {
            entries.forEach((entry) => {
              if (!entry.isIntersecting) return;
              entry.target.classList.add("is-visible");
              revealObserver.unobserve(entry.target);
            });
          },
          { threshold: 0.06, rootMargin: "0px 0px -36px 0px" }
        )
      : null;

  function observeReveals(root = document) {
    const nodes = root.querySelectorAll("[data-reveal]:not(.is-visible)");
    if (!revealObserver) {
      nodes.forEach((node) => node.classList.add("is-visible"));
      return;
    }
    nodes.forEach((node) => revealObserver.observe(node));
  }

  /* ---------- helpers ---------- */

  const ESC_MAP = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  };
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ESC_MAP[ch]);
  const normalize = (value) =>
    String(value ?? "")
      .normalize("NFKC")
      .toLowerCase()
      .replace(/\s+/g, " ")
      .trim();

  const state = {
    genre: "all",
    query: "",
    sort: "default",
    view: localStorage.getItem("playlist-view") === "list" ? "list" : "grid",
    heroId: null,
    dialogId: null,
  };

  const els = {
    toc: $("#toc"),
    grid: $("#grid"),
    empty: $("#empty"),
    emptyReset: $("#empty-reset"),
    resultCount: $("#result-count"),
    filterNote: $("#filter-note"),
    filterNoteText: $("#filter-note-text"),
    clearFilter: $("#clear-filter"),
    search: $("#search"),
    searchClear: $("#search-clear"),
    sort: $("#sort"),
    viewButtons: $$("[data-view]"),
    shuffle: $("#shuffle"),
    spin: $("#spin"),
    toTop: $("#to-top"),
    progress: $("#progress"),
    dialog: $("#song-dialog"),
    dialogClose: $("#dialog-close"),
    dialogCover: $("#dialog-cover"),
    dialogCoverWrap: $("#dialog-cover")?.closest(".sheet__cover") || null,
    dialogIndex: $("#dialog-index"),
    dialogTitle: $("#dialog-title"),
    dialogArtist: $("#dialog-artist"),
    dialogAlbum: $("#dialog-album"),
    dialogTags: $("#dialog-tags"),
    dialogQQ: $("#dialog-qq"),
    dialogNetease: $("#dialog-netease"),
    dialogShare: $("#dialog-share"),
    elsewhereDialog: $("#elsewhere-dialog"),
    elsewhereOpen: $$("[data-elsewhere]"),
    elsewhereClose: $("#elsewhere-close"),
    toast: $("#toast"),
    heroCoverBtn: $("#hero-cover-btn"),
    heroCover: $("#hero-cover"),
    heroPlate: $("#hero-plate"),
    heroTitle: $("#hero-song-title"),
    heroArtist: $("#hero-artist"),
    heroGenre: $("#hero-genre"),
    heroCatalog: $("#hero-catalog"),
    heroCaption: $(".cover__caption"),
  };

  const collator = new Intl.Collator("zh-CN", { sensitivity: "base", numeric: true });
  const BASE_TITLE = document.title;
  let searchTimer = 0;
  let toastTimer = 0;
  let swapTimer = 0;

  /* ---------- view ---------- */

  function applyView(view, persist) {
    state.view = view === "list" ? "list" : "grid";
    els.grid.classList.toggle("is-list", state.view === "list");
    els.viewButtons.forEach((button) => {
      const active = button.dataset.view === state.view;
      button.setAttribute("aria-pressed", String(active));
      button.classList.toggle("is-active", active);
    });
    if (persist) localStorage.setItem("playlist-view", state.view);
  }

  /* ---------- data / filtering ---------- */

  function toSeconds(duration) {
    if (!duration) return Number.POSITIVE_INFINITY;
    const parts = String(duration).split(":").map(Number);
    if (parts.some(Number.isNaN)) return Number.POSITIVE_INFINITY;
    return parts.reduce((total, part) => total * 60 + part, 0);
  }

  function getFiltered() {
    const query = normalize(state.query);
    const list = DATA.songs.filter((song) => {
      if (state.genre !== "all" && song.genre !== state.genre) return false;
      if (!query) return true;
      return (
        normalize(song.title).includes(query) ||
        normalize(song.artist).includes(query) ||
        normalize(song.album).includes(query)
      );
    });

    if (state.sort === "title") {
      list.sort((a, b) => collator.compare(a.title, b.title) || collator.compare(a.artist, b.artist));
    } else if (state.sort === "artist") {
      list.sort((a, b) => collator.compare(a.artist, b.artist) || collator.compare(a.title, b.title));
    } else if (state.sort === "album") {
      list.sort((a, b) => {
        if (!a.album && !b.album) return collator.compare(a.title, b.title);
        if (!a.album) return 1;
        if (!b.album) return -1;
        return collator.compare(a.album, b.album) || collator.compare(a.title, b.title);
      });
    } else if (state.sort === "duration") {
      list.sort(
        (a, b) => toSeconds(a.duration) - toSeconds(b.duration) || collator.compare(a.title, b.title)
      );
    }
    return list;
  }

  /* ---------- render ---------- */

  function cardHTML(song, index) {
    const cover = song.cover || song.coverRemote || "";
    const fallback = song.coverRemote && song.coverRemote !== cover ? song.coverRemote : "";
    const isLocal = cover && cover !== song.coverRemote;
    const img = cover
      ? `<img src="${esc(cover)}" alt="${esc(song.title)} - ${esc(song.artist)}"
            loading="lazy" decoding="async" data-fallback="${esc(isLocal ? fallback : "")}">`
      : "";

    const album = song.album ? `<p class="song-card__album">${esc(song.album)}</p>` : "";
    const language =
      song.language && song.language !== "其他" ? `<span>${esc(song.language)}</span>` : "";
    const duration = song.duration ? `<span>${esc(song.duration)}</span>` : "";

    return `
      <article class="song-card" data-id="${esc(song.id)}" tabindex="0" role="button"
        aria-label="查看 ${esc(song.title)} 详情">
        <p class="song-card__folio">
          <span class="song-card__num"><span class="song-card__no">No. </span>${String(song.id).padStart(3, "0")}</span>
          <span class="song-card__open" aria-hidden="true">打开 ↗</span>
        </p>
        <div class="song-card__cover${cover ? "" : " is-empty"}">
          ${img}
        </div>
        <div class="song-card__body">
          <h3 class="song-card__title">${esc(song.title)}</h3>
          <p class="song-card__artist">${esc(song.artist)}</p>
          ${album}
          <p class="song-card__meta">
            <span>${esc(song.genre)}</span>${language}${duration}
          </p>
        </div>
      </article>`;
  }

  function render() {
    const list = getFiltered();
    els.grid.innerHTML = list.map(cardHTML).join("");
    els.empty.hidden = list.length > 0;
    updateResultCount(list.length);
  }

  function updateResultCount(count) {
    const total = DATA.stats.songs;
    const parts = [];
    if (state.genre !== "all") parts.push(state.genre);
    const query = state.query.trim();
    if (query) parts.push(`“${query}”`);

    if (count === total && parts.length === 0) {
      els.resultCount.textContent = `共 ${total} 首 · 按风格收好的私人歌单`;
    } else {
      els.resultCount.textContent = `找到 ${count} 首${parts.length ? " · " + parts.join(" · ") : ""}`;
    }
  }

  /* ---------- contents (table of contents) ---------- */

  function renderToc() {
    const rows = [{ value: "all", name: "全部", count: DATA.stats.songs }].concat(
      DATA.genres.map((genre) => ({ value: genre.name, name: genre.name, count: genre.count }))
    );
    els.toc.innerHTML = rows
      .map((row, index) => {
        const active = row.value === state.genre;
        return `
          <li class="toc__row">
            <button class="toc__item${active ? " is-active" : ""}" type="button"
              data-genre="${esc(row.value)}" aria-pressed="${active}">
              <span class="toc__num">${String(index).padStart(2, "0")}</span>
              <span class="toc__name">${esc(row.name)}</span>
              <span class="toc__leader" aria-hidden="true"></span>
              <span class="toc__count">${row.count}</span>
            </button>
          </li>`;
      })
      .join("");
  }

  function updateGenreUI() {
    $$(".toc__item", els.toc).forEach((item) => {
      const active = item.dataset.genre === state.genre;
      item.classList.toggle("is-active", active);
      item.setAttribute("aria-pressed", String(active));
    });

    if (els.filterNote && els.filterNoteText) {
      const active = state.genre !== "all";
      els.filterNote.hidden = !active;
      if (active) els.filterNoteText.textContent = `正在翻阅 · ${state.genre}`;
    }
  }

  function applyGenre(value, options = {}) {
    state.genre = value;
    updateGenreUI();
    render();
    if (options.scroll) {
      const target = $("#collection");
      if (target) target.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "start" });
    }
  }

  /* ---------- hero plate (cover story) ---------- */

  function paintHero(song) {
    if (!song) return;
    state.heroId = song.id;
    const cover = song.cover || song.coverRemote || "";
    const fallback = song.coverRemote && song.coverRemote !== cover ? song.coverRemote : "";

    if (els.heroCover) {
      if (cover) {
        els.heroCover.hidden = false;
        els.heroCover.style.visibility = "visible";
        els.heroCover.dataset.fallback = fallback;
        els.heroCover.dataset.triedFallback = "";
        els.heroCover.src = cover;
        els.heroCover.alt = `${song.title} - ${song.artist}`;
      } else {
        els.heroCover.hidden = true;
      }
      els.heroPlate?.classList.toggle("is-empty", !cover);
    }

    if (els.heroTitle) els.heroTitle.textContent = song.title;
    if (els.heroArtist) els.heroArtist.textContent = song.artist;
    if (els.heroGenre) els.heroGenre.textContent = song.genre;
    if (els.heroCatalog) els.heroCatalog.textContent = "No. " + String(song.id).padStart(3, "0");
    if (els.heroCoverBtn) {
      els.heroCoverBtn.setAttribute("aria-label", `查看 ${song.title} 详情`);
    }
  }

  function setHeroShowcase(song, animate) {
    if (!song) return;
    if (!animate || reduceMotion()) {
      paintHero(song);
      return;
    }

    // 翻页感：先让当前这张淡出，再换上新的一页。
    clearTimeout(swapTimer);
    els.heroPlate?.parentElement?.classList.add("is-swapping");
    els.heroCaption?.classList.add("is-swapping");
    swapTimer = window.setTimeout(() => {
      paintHero(song);
      els.heroPlate?.parentElement?.classList.remove("is-swapping");
      els.heroCaption?.classList.remove("is-swapping");
    }, 280);
  }

  function spinShowcase(animate = true) {
    if (!DATA.songs.length) return;
    const pool = DATA.songs;
    let next = pool[Math.floor(Math.random() * pool.length)];
    if (pool.length > 1 && next.id === state.heroId) {
      next = pool[(pool.indexOf(next) + 1) % pool.length];
    }
    setHeroShowcase(next, animate);
  }

  /* ---------- share ---------- */

  function fallbackCopy(text) {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    try {
      document.execCommand("copy");
    } finally {
      area.remove();
    }
  }

  async function shareSong() {
    const song = DATA.songs.find((item) => item.id === state.dialogId);
    if (!song) return;
    const url = new URL(window.location.href);
    url.searchParams.set("song", song.id);
    url.hash = "";
    const shareData = {
      title: `${song.title} · LinSifan 喜欢的音乐`,
      text: `${song.title} — ${song.artist}`,
      url: url.href,
    };

    const isTouch = window.matchMedia("(pointer: coarse)").matches;
    if (isTouch && typeof navigator.share === "function") {
      try {
        await navigator.share(shareData);
        return;
      } catch (error) {
        if (error && error.name === "AbortError") return;
      }
    }

    // 先给即时反馈，再异步写剪贴板；避免无焦点环境下 Promise 一直不返回。
    toast("单曲链接已复制");
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(url.href).catch(() => fallbackCopy(url.href));
    } else {
      fallbackCopy(url.href);
    }
  }

  /* ---------- dialog ---------- */

  function setDialogCover(song) {
    const cover = song.cover || song.coverRemote || "";
    const fallback = song.coverRemote && song.coverRemote !== cover ? song.coverRemote : "";
    const wrap = els.dialogCoverWrap;

    if (!cover) {
      els.dialogCover.hidden = true;
      els.dialogCover.removeAttribute("src");
      wrap?.classList.add("is-empty");
      return;
    }

    els.dialogCover.hidden = false;
    els.dialogCover.style.visibility = "visible";
    els.dialogCover.dataset.triedFallback = "";
    els.dialogCover.dataset.fallback = fallback;
    els.dialogCover.src = cover;
    els.dialogCover.alt = `${song.title} - ${song.artist}`;
    wrap?.classList.remove("is-empty");
  }

  function openDialog(id) {
    const song = DATA.songs.find((item) => item.id === id);
    if (!song) return;

    els.dialogIndex.textContent = `No. ${song.id}`;
    els.dialogTitle.textContent = song.title;
    els.dialogArtist.textContent = song.artist;
    els.dialogAlbum.textContent = song.album || "未知专辑";
    els.dialogQQ.href = song.qqUrl;
    els.dialogNetease.href = song.neteaseUrl;

    const tags = [song.genre];
    if (song.language && song.language !== "其他") tags.push(song.language);
    if (song.duration) tags.push(song.duration);
    els.dialogTags.innerHTML = tags.map((tag) => `<span>${esc(tag)}</span>`).join("");

    setDialogCover(song);

    state.dialogId = song.id;
    document.title = `${song.title} · ${song.artist} — LinSifan`;
    const url = new URL(window.location.href);
    url.searchParams.set("song", song.id);
    window.history.replaceState(null, "", url);

    if (!els.dialog.open) els.dialog.showModal();
    document.body.classList.add("dialog-open");
  }

  function closeDialog() {
    if (els.dialog.open) els.dialog.close();
  }

  /* ---------- toast ---------- */

  function toast(message) {
    els.toast.textContent = message;
    els.toast.classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => els.toast.classList.remove("is-visible"), 2200);
  }

  /* ---------- stats & static numbers ---------- */

  function animateCount(element, target) {
    if (reduceMotion()) {
      element.textContent = target;
      return;
    }
    const start = performance.now();
    const duration = 900;
    function tick(now) {
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = Math.round(target * eased);
      if (progress < 1) requestAnimationFrame(tick);
      else element.textContent = target;
    }
    requestAnimationFrame(tick);
  }

  function setText(selector, value) {
    const node = $(selector);
    if (node) node.textContent = value;
  }

  function initStats() {
    const targets = {
      songs: DATA.stats.songs,
      artists: DATA.stats.artists,
      albums: DATA.stats.albums,
      genres: DATA.stats.genres,
    };
    $$("[data-count]").forEach((element) => {
      const target = targets[element.dataset.stat];
      if (typeof target === "number") {
        element.dataset.count = target;
        animateCount(element, target);
      }
    });

    const total = DATA.stats.songs;
    const genres = DATA.stats.genres;
    setText("#hero-count", total);
    setText("#about-total", total);
    setText("#about-tracks", total);
    setText("#about-genres", genres);
    setText("#footer-total", total);
    setText("#footer-genres", genres);

    if (DATA.updated) {
      const pretty = String(DATA.updated).replace(/-/g, ".");
      setText("#updated", pretty);
      setText("#about-updated", pretty);
    }
  }

  /* ---------- reading progress on the masthead rule ---------- */

  function updateProgress() {
    if (!els.progress) return;
    const doc = document.documentElement;
    const max = doc.scrollHeight - window.innerHeight;
    const ratio = max > 0 ? Math.min(Math.max(window.scrollY / max, 0), 1) : 0;
    els.progress.style.transform = `scaleX(${ratio.toFixed(4)})`;
  }

  /* ---------- events ---------- */

  function bindEvents() {
    els.viewButtons.forEach((button) => {
      button.addEventListener("click", () => applyView(button.dataset.view, true));
    });

    els.toc.addEventListener("click", (event) => {
      const item = event.target.closest(".toc__item");
      if (!item) return;
      applyGenre(item.dataset.genre, { scroll: true });
    });

    if (els.clearFilter) {
      els.clearFilter.addEventListener("click", () => applyGenre("all"));
    }

    els.search.addEventListener("input", () => {
      state.query = els.search.value;
      els.searchClear.hidden = !els.search.value;
      clearTimeout(searchTimer);
      searchTimer = window.setTimeout(render, 120);
    });

    els.search.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        if (els.search.value) {
          els.search.value = "";
          state.query = "";
          els.searchClear.hidden = true;
          render();
        } else {
          els.search.blur();
        }
      }
    });

    els.searchClear.addEventListener("click", () => {
      els.search.value = "";
      state.query = "";
      els.searchClear.hidden = true;
      render();
      els.search.focus();
    });

    els.sort.addEventListener("change", () => {
      state.sort = els.sort.value;
      render();
    });

    els.grid.addEventListener("click", (event) => {
      if (event.target.closest("a")) return;
      const card = event.target.closest(".song-card");
      if (card) openDialog(card.dataset.id);
    });

    els.grid.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      if (event.target.closest("a")) return;
      const card = event.target.closest(".song-card");
      if (card) {
        event.preventDefault();
        openDialog(card.dataset.id);
      }
    });

    els.grid.addEventListener(
      "error",
      (event) => {
        const image = event.target;
        if (!(image instanceof HTMLImageElement)) return;
        const fallback = image.dataset.fallback;
        if (fallback && image.dataset.triedFallback !== "1") {
          image.dataset.triedFallback = "1";
          image.src = fallback;
        } else {
          image.hidden = true;
          image.closest(".song-card__cover")?.classList.add("is-empty");
        }
      },
      true
    );

    els.dialogCover.addEventListener("error", () => {
      const fallback = els.dialogCover.dataset.fallback;
      if (fallback && els.dialogCover.dataset.triedFallback !== "1") {
        els.dialogCover.dataset.triedFallback = "1";
        els.dialogCover.src = fallback;
      } else {
        els.dialogCover.hidden = true;
        els.dialogCoverWrap?.classList.add("is-empty");
      }
    });

    els.dialogClose.addEventListener("click", closeDialog);
    if (els.dialogShare) els.dialogShare.addEventListener("click", shareSong);

    els.dialog.addEventListener("click", (event) => {
      if (event.target === els.dialog) closeDialog();
    });

    els.dialog.addEventListener("close", () => {
      document.body.classList.remove("dialog-open");
      document.title = BASE_TITLE;
      state.dialogId = null;
      const url = new URL(window.location.href);
      if (url.searchParams.has("song")) {
        url.searchParams.delete("song");
        window.history.replaceState(null, "", url);
      }
    });

    els.elsewhereOpen.forEach((button) => {
      button.addEventListener("click", () => {
        if (els.elsewhereDialog && !els.elsewhereDialog.open) els.elsewhereDialog.showModal();
      });
    });
    if (els.elsewhereClose) {
      els.elsewhereClose.addEventListener("click", () => {
        if (els.elsewhereDialog && els.elsewhereDialog.open) els.elsewhereDialog.close();
      });
    }
    if (els.elsewhereDialog) {
      els.elsewhereDialog.addEventListener("click", (event) => {
        if (event.target === els.elsewhereDialog) els.elsewhereDialog.close();
      });
    }

    els.shuffle.addEventListener("click", () => {
      const pool = getFiltered();
      if (!pool.length) {
        toast("这一页没有可翻的曲目");
        return;
      }
      const song = pool[Math.floor(Math.random() * pool.length)];
      openDialog(song.id);
    });
    if (els.spin) els.spin.addEventListener("click", () => spinShowcase(true));
    if (els.heroCoverBtn) {
      els.heroCoverBtn.addEventListener("click", () => {
        if (state.heroId) openDialog(state.heroId);
      });
    }
    if (els.heroCover) {
      els.heroCover.addEventListener("error", () => {
        const fallback = els.heroCover.dataset.fallback;
        if (fallback && els.heroCover.dataset.triedFallback !== "1") {
          els.heroCover.dataset.triedFallback = "1";
          els.heroCover.src = fallback;
        } else {
          els.heroCover.hidden = true;
          els.heroPlate?.classList.add("is-empty");
        }
      });
    }

    els.emptyReset.addEventListener("click", () => {
      state.query = "";
      state.sort = "default";
      els.search.value = "";
      els.searchClear.hidden = true;
      els.sort.value = "default";
      applyGenre("all");
      els.search.focus();
    });

    els.toTop.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: reduceMotion() ? "auto" : "smooth" });
    });

    let ticking = false;
    window.addEventListener(
      "scroll",
      () => {
        if (ticking) return;
        ticking = true;
        window.requestAnimationFrame(() => {
          els.toTop.classList.toggle("is-visible", window.scrollY > 700);
          updateProgress();
          ticking = false;
        });
      },
      { passive: true }
    );
    window.addEventListener("resize", updateProgress, { passive: true });

    document.addEventListener("keydown", (event) => {
      const target = event.target;
      const typing =
        target instanceof HTMLElement &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable);
      if (event.key === "/" && !typing && !event.metaKey && !event.ctrlKey && !event.altKey) {
        event.preventDefault();
        els.search.focus();
      }
    });
  }

  /* ---------- init ---------- */

  applyView(state.view, false);
  renderToc();
  updateGenreUI();
  initStats();
  bindEvents();
  render();
  spinShowcase(false);
  observeReveals(document);
  updateProgress();

  // 首屏入场：报头与封面依次落位。
  window.requestAnimationFrame(() => {
    document.body.classList.add("is-ready");
  });

  if ($("#year")) $("#year").textContent = new Date().getFullYear();

  const initialSong = new URLSearchParams(window.location.search).get("song");
  if (initialSong) openDialog(initialSong);
})();
