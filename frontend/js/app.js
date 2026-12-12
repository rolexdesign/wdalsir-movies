/* Router, views and interactions for WdAlsir Movies. */
const State = {
  meta: null,
  heroItems: [],
  heroIndex: 0,
  heroTimer: null,
  currentItem: null,
  pager: null,
  token: 0,
};

const CATEGORY_MAP = {
  movie: ["trending", "popular", "top_rated", "upcoming", "now_playing"],
  series: ["trending", "popular", "top_rated", "on_the_air"],
  anime: ["trending", "popular", "top_rated"],
};

const ROUTE_FOR_TYPE = { movie: "movies", series: "series", anime: "anime" };
const TYPE_FOR_ROUTE = { movies: "movie", series: "series", anime: "anime" };

/* ---------------------------------------------------------------- router */
function parseRoute() {
  const raw = location.hash.replace(/^#\/?/, "");
  const [pathPart, queryPart] = raw.split("?");
  const segments = pathPart.split("/").filter(Boolean).map((part) => decodeURIComponent(part));
  return { name: segments[0] || "home", segments, params: new URLSearchParams(queryPart || "") };
}

function setActiveNav(name) {
  document.querySelectorAll("[data-nav]").forEach((link) => {
    link.classList.toggle("active", link.dataset.nav === name);
  });
}

function scrollToTop() {
  window.scrollTo({ top: 0 });
}

/* ---------------------------------------------------------------- pieces */
function heroMarkup(item) {
  if (!item) return "";
  const href = `#/title/${item.type || "movie"}/${encodeURIComponent(item.id)}`;
  const rating = UI.rating(item.rating);
  const meta = [item.year, rating ? `★ ${rating}` : null, (item.genres || []).slice(0, 3).join(" · ")]
    .filter(Boolean)
    .join(" &nbsp;·&nbsp; ");
  const dots = State.heroItems.length > 1
    ? `<div class="hero-dots">${State.heroItems
        .map((_, index) => `<button type="button" data-action="hero-dot" data-index="${index}" aria-label="${index + 1}"
            class="${index === State.heroIndex ? "active" : ""}"></button>`)
        .join("")}</div>`
    : "";
  return `
    <section class="hero">
      <div class="hero-bg">${item.backdrop || item.poster
        ? `<picture>
             <source media="(min-width: 720px)" srcset="${UI.attr(item.backdrop || item.poster)}">
             <img src="${UI.attr(UI.small(item.backdrop || item.poster))}" alt="" width="342" height="192"
               fetchpriority="high" decoding="async">
           </picture>`
        : ""}</div>
      <div class="hero-content">
        <span class="hero-badge">${t("home.badge")} · ${UI.mediaLabel(item.type)}</span>
        <h1 class="hero-title" dir="auto">${UI.esc(item.title)}</h1>
        <div class="hero-meta">${meta}</div>
        <p class="hero-overview" dir="auto">${UI.esc(item.overview || "")}</p>
        <div class="hero-actions">
          <a class="btn btn-primary" href="${href}">▶ ${t("hero.watch")}</a>
          <a class="btn btn-ghost" href="${href}">${t("hero.details")}</a>
        </div>
      </div>
      ${dots}
    </section>`;
}

function sectionMarkup(row) {
  const route = ROUTE_FOR_TYPE[row.media_type] || "movies";
  const free = row.category === "free";
  return `
    <section class="section ${free ? "section-free" : ""}">
      <div class="section-head">
        <h2>${t(free ? "cat.free" : `cat.${row.category}`)}<span> · ${UI.mediaLabel(row.media_type)}</span></h2>
        ${free ? "" : `<a href="#/${route}?category=${row.category}">${t(`seeAll.${row.media_type}`)}</a>`}
      </div>
      ${free ? `<p class="section-sub muted small">${t("cat.freeHint")}</p>` : ""}
      ${UI.row(row.items)}
    </section>`;
}

function playerMarkup({ url, poster, embed, fallback, videoId, altIds }) {
  const isYouTube = !!videoId;
  const body = isYouTube
    ? `<div id="yt-slot" class="yt-slot"></div>
       <div class="player-status" id="player-status" role="status" aria-live="polite">
         <span class="ps-spin" aria-hidden="true"></span>
         <span class="ps-text"><span id="ps-msg">${t("player.buffering")}</span></span>
       </div>`
    : embed
      ? `<iframe src="${UI.attr(url)}" title="player"
           allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowfullscreen></iframe>`
      : `<video id="wd-player" class="wd-video" controls playsinline webkit-playsinline preload="metadata"
           poster="${UI.attr(poster || "")}" src="${UI.attr(url)}">${t("player.unsupported")}</video>`;
  const status = embed
    ? ""
    : `<div class="player-status" id="player-status" role="status" aria-live="polite">
         <span class="ps-spin" aria-hidden="true"></span>
         <span class="ps-text"><span id="ps-msg">${t("player.buffering")}</span> <b id="ps-pct">0%</b></span>
         <div class="ps-bar"><i id="ps-fill"></i></div>
         <button class="btn btn-sm btn-ghost" id="ps-retry" data-action="player-retry" hidden>${t("player.retry")}</button>
       </div>`;
  return `
    <div class="player-shell">
      <div class="player-frame ${embed ? "is-embed" : "is-video"}">${body}${status}</div>
      <div class="player-bar">
        <label class="quality">
          <span>${t("player.quality")}</span>
          <select id="player-quality" class="select select-sm">
            <option value="auto">${t("player.qualityAuto")}</option>
            <option value="saver">${t("player.qualitySaver")}</option>
            <option value="best">${t("player.qualityBest")}</option>
          </select>
        </label>
        <a class="btn btn-ghost btn-sm" href="${UI.attr(fallback)}" target="_blank" rel="noopener">${t("player.openSource")} ↗</a>
        <button class="btn btn-primary btn-sm" data-action="close-modal">${t("player.close")}</button>
      </div>
      <p class="player-hint muted small">${t("player.hint")}</p>
    </div>`;
}

function attachPlayerFeedback(video) {
  const status = document.getElementById("player-status");
  const msg = document.getElementById("ps-msg");
  const pct = document.getElementById("ps-pct");
  const fill = document.getElementById("ps-fill");
  const retry = document.getElementById("ps-retry");
  const openedAt = Date.now();

  const bufferedPercent = () => {
    try {
      if (!video.duration || !video.buffered.length) return 0;
      const end = video.buffered.end(video.buffered.length - 1);
      return Math.max(0, Math.min(100, Math.round((end / video.duration) * 100)));
    } catch (error) {
      return 0;
    }
  };
  const paint = () => {
    const value = bufferedPercent();
    if (pct) pct.textContent = `${value}%`;
    if (fill) fill.style.width = `${value}%`;
  };
  const hide = () => { if (status) status.classList.add("is-hidden"); };
  const show = (text) => {
    if (status) status.classList.remove("is-hidden");
    if (msg) msg.textContent = text;
    if (retry) retry.hidden = false;
    paint();
  };

  video.addEventListener("loadedmetadata", paint);
  video.addEventListener("progress", paint);
  video.addEventListener("timeupdate", () => { if (!video.paused) paint(); });
  video.addEventListener("playing", hide);
  video.addEventListener("waiting", () => show(t("player.buffering")));
  video.addEventListener("stalled", () => show(t("player.buffering")));
  video.addEventListener("error", () => show(t("player.error")));
  video.addEventListener("canplay", () => { if (Date.now() - openedAt < 60000) hide(); });

  // A source that never produces a frame should say so, not spin forever.
  setTimeout(() => {
    if (video.currentTime > 0 || video.readyState >= 3) return;
    show(t("player.slow"));
  }, 15000);
}

/* ------------------------------------------------------------ youtube player */
const Quality = {
  get() {
    return localStorage.getItem("wdalsir.quality") || (Net.small ? "saver" : "auto");
  },
  set(value) { localStorage.setItem("wdalsir.quality", value); },
};

function loadYouTubeApi() {
  if (window.YT && window.YT.Player) return Promise.resolve(window.YT);
  if (!window.__wdYtPromise) {
    window.__wdYtPromise = new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error("youtube api timeout")), 8000);
      window.onYouTubeIframeAPIReady = () => {
        clearTimeout(timer);
        resolve(window.YT);
      };
      const tag = document.createElement("script");
      tag.src = "https://www.youtube.com/iframe_api";
      tag.onerror = () => { clearTimeout(timer); reject(new Error("youtube api blocked")); };
      document.head.appendChild(tag);
    });
  }
  return window.__wdYtPromise;
}

function mountYouTube(ids, quality) {
  const slot = document.getElementById("yt-slot");
  if (!slot || !ids.length) return;
  const queue = ids.slice();
  const fail = () => {
    const next = queue.shift();
    if (next) {
      build(next);
      return;
    }
    slot.innerHTML = `<div class="player-fail"><p>${t("player.noEmbed")}</p></div>`;
    const status = document.getElementById("player-status");
    if (status) status.classList.add("is-hidden");
  };
  const build = (videoId) => {
    slot.innerHTML = '<div id="yt-player"></div>';
    try {
      const player = new window.YT.Player("yt-player", {
        videoId,
        playerVars: { autoplay: 1, playsinline: 1, rel: 0, modestbranding: 1 },
        events: {
          onReady: (event) => {
            const status = document.getElementById("player-status");
            if (status) status.classList.add("is-hidden");
            applyQuality(event.target, quality);
            event.target.playVideo();
          },
          onError: () => fail(),
        },
      });
      window.__wdPlayer = player;
    } catch (error) {
      fail();
    }
  };
  build(queue.shift());
}

function applyQuality(player, quality) {
  if (!player || !player.setPlaybackQuality) return;
  const wanted = quality === "saver" ? "small" : quality === "best" ? "hd720" : "default";
  try { player.setPlaybackQuality(wanted); } catch (error) { /* the player decides */ }
}

function openPlayer(trigger) {
  const kind = trigger.dataset.kind;
  const url = trigger.dataset.url;
  if (kind !== "video" && kind !== "embed") {
    // Never throw someone into a popup. Point them at the services listed in the page.
    const panel = document.getElementById("sources");
    if (panel) panel.scrollIntoView({ behavior: "smooth", block: "center" });
    UI.toast(t("player.pickService"));
    return;
  }
  const videoId = trigger.dataset.video || "";
  const altIds = (trigger.dataset.alts || "").split(",").filter(Boolean);
  UI.modal(playerMarkup({
    url,
    poster: trigger.dataset.poster,
    embed: kind === "embed",
    fallback: trigger.dataset.fallback || url,
    videoId,
    altIds,
  }));

  const qualitySelect = document.getElementById("player-quality");
  const quality = Quality.get();
  if (qualitySelect) {
    qualitySelect.value = quality;
    qualitySelect.addEventListener("change", () => {
      Quality.set(qualitySelect.value);
      applyQuality(window.__wdPlayer, qualitySelect.value);
    });
  }

  if (videoId) {
    loadYouTubeApi()
      .then(() => mountYouTube([videoId].concat(altIds), quality))
      .catch(() => {
        // No API: fall back to a plain embed of the first upload.
        const slot = document.getElementById("yt-slot");
        if (slot) {
          slot.innerHTML = `<iframe src="${UI.attr(url)}" title="player"
            allow="autoplay; fullscreen; encrypted-media; picture-in-picture" allowfullscreen></iframe>`;
        }
      });
    return;
  }

  const video = document.getElementById("wd-player");
  if (video) {
    attachPlayerFeedback(video);
    const started = video.play();
    if (started && started.catch) started.catch(() => {});
  }
}

function sourceAccessLabel(source) {
  const label = source.source_label;
  if (label && typeof label === "object") return label[Lang.current] || label.en;
  if (typeof label === "string") return label;
  return source.source_type ? t(`title.${source.source_type}`) : "";
}

function sourceMarkup(source) {
  const inPlatform = source.kind === "video" || source.kind === "embed";
  const access = source.access || (source.source_type === "free" ? "free_ads" : source.source_type) || "";
  const freeAccess = access === "free_no_account" || access === "free_ads";
  const typeLabel = sourceAccessLabel(source);
  // The badge already says what kind of access it is; the line below carries the rest.
  const sub = [
    source.price ? `$${source.price}` : "",
    source.quality || "",
    source.label && typeof source.label === "string" ? source.label : "",
  ]
    .filter(Boolean)
    .join(" · ");
  const badge = freeAccess
    ? `<span class="tag free">${UI.esc(typeLabel)}</span>`
    : source.kind === "video"
      ? `<span class="tag on">${t("title.direct")}</span>`
      : source.kind === "embed"
        ? `<span class="tag on">${t("title.embed")}</span>`
        : `<span class="tag">${UI.esc(typeLabel)}</span>`;
  const control = inPlatform
    ? `<button class="btn btn-sm btn-primary"
         data-action="play-source" data-url="${UI.attr(source.url)}" data-kind="${UI.attr(source.kind)}"
         data-poster="${UI.attr(source.poster || "")}" data-name="${UI.attr(source.name || "")}"
         data-video="${UI.attr(source.video_id || "")}" data-alts="${UI.attr((source.alt_video_ids || []).join(","))}"
         data-fallback="${UI.attr(source.fallback || source.url)}">${t("title.play")}</button>`
    : `<a class="btn btn-sm btn-ghost" href="${UI.attr(source.url)}" target="_blank" rel="noopener">${t("title.open")} ↗</a>`;
  return `
    <div class="source-item">
      <div class="source-icon">${inPlatform ? "▶" : "↗"}</div>
      <div class="source-main">
        <div class="source-name">${UI.esc(source.name)} ${badge}</div>
        <div class="source-sub">${UI.esc(sub)}</div>
      </div>
      ${control}
    </div>`;
}

/* ----------------------------------------------------------------- views */
async function viewHome() {
  const data = await Api.home();
  State.heroItems = data.hero || [];
  State.heroIndex = 0;
  if (!data.rows.length) {
    return `<div class="section">${UI.empty("🎬", t("home.title"), t("home.subtitle"))}</div>`;
  }
  return `
    <div id="hero-wrap">${heroMarkup(State.heroItems[0])}</div>
    ${data.notice ? UI.notice(data.notice) : ""}
    ${data.rows.map(sectionMarkup).join("")}`;
}

async function viewCatalog(type, params) {
  const category = params.get("category") || "trending";
  const genre = params.get("genre") || "";
  const [data, genreData] = await Promise.all([
    Api.catalog(type, { category, genre }),
    Api.genres(type).catch(() => ({ genres: [] })),
  ]);
  State.pager = { type, category, genre, page: data.page || 1, hasMore: !!data.has_more };
  const route = ROUTE_FOR_TYPE[type];
  const chips = (CATEGORY_MAP[type] || ["trending"])
    .map((value) => `<a class="chip ${value === category ? "active" : ""}"
        href="#/${route}?category=${value}${genre ? `&genre=${encodeURIComponent(genre)}` : ""}">${t(`cat.${value}`)}</a>`)
    .join("");
  const genreOptions = [`<option value="">${t("filter.all")}</option>`]
    .concat(
      (genreData.genres || []).map(
        (entry) => `<option value="${UI.attr(entry.name || entry.id)}" ${entry.name === genre ? "selected" : ""}>${UI.esc(entry.name)}</option>`
      )
    )
    .join("");
  const body = data.items.length
    ? `<div class="grid-cards" id="catalog-grid">${data.items.map(UI.card).join("")}</div>
       <div style="text-align:center;margin-top:26px">
         ${State.pager.hasMore ? `<button class="btn btn-ghost" id="load-more">${t("common.loadMore")}</button>` : ""}
       </div>`
    : UI.empty("🍿", t(`nav.${route}`), t("title.noSources"));
  return `
    <div class="page-head">
      <h1>${t(`nav.${route}`)}</h1>
      <p>${t("home.subtitle")}</p>
    </div>
    <div class="filter-bar">
      ${chips}
      <select class="select" id="genre-select" aria-label="${t("filter.genre")}">${genreOptions}</select>
    </div>
    ${data.notice ? UI.notice(data.notice) : ""}
    ${body}`;
}

async function viewSearch(params) {
  const query = (params.get("q") || "").trim();
  const type = params.get("type") || "all";
  const typeChips = ["all", "movie", "series", "anime"]
    .map((value) => `<a class="chip ${value === type ? "active" : ""}"
        href="#/search?q=${encodeURIComponent(query)}&type=${value}">${value === "all" ? t("search.all") : UI.mediaLabel(value)}</a>`)
    .join("");
  if (!query) {
    return `
      <div class="page-head"><h1>${t("search.title")}</h1><p>${t("search.start")}</p></div>
      <div class="filter-bar">${typeChips}</div>`;
  }
  const data = await Api.search(query, type);
  const body = data.items.length
    ? UI.grid(data.items)
    : UI.empty("🔍", t("search.resultsFor", { q: query }), t("search.empty"));
  return `
    <div class="page-head"><h1>${t("search.title")}</h1><p>${t("search.resultsFor", { q: UI.esc(query) })}</p></div>
    <div class="filter-bar">${typeChips}</div>
    ${body}`;
}

function collectionMarkup(collection, currentId) {
  const parts = (collection && collection.items) || [];
  if (!parts.length) return "";
  return `
    <section class="collection">
      <div class="collection-head">
        <h2>${UI.esc(collection.name || t("title.collection"))}</h2>
        <span>${t("title.partsCount", { n: parts.length })}</span>
      </div>
      <div class="collection-track">
        ${parts.map((part, index) => {
          const active = part.id === currentId;
          return `<a class="part ${active ? "current" : ""}" href="#/title/${part.type || "movie"}/${encodeURIComponent(part.id)}">
            <div class="part-thumb">
              ${part.poster ? `<img src="${UI.attr(part.poster)}" alt="${UI.attr(part.title)}" loading="lazy">` : ""}
              <span class="part-num">${index + 1}</span>
            </div>
            <span class="part-title" dir="auto">${UI.esc(part.title)}</span>
            <span class="part-year">${UI.esc(part.year || "")}</span>
          </a>`;
        }).join("")}
      </div>
    </section>`;
}

async function viewTitle(type, id) {
  const [data, status] = await Promise.all([
    Api.title(type, id),
    Api.libraryStatus(type, id).catch(() => ({ lists: [] })),
  ]);
  const item = data.item;
  State.currentItem = item;
  const inFav = (status.lists || []).includes("favourites");
  const inWatch = (status.lists || []).includes("watchlist");
  const rating = UI.rating(item.rating);

  const facts = [
    item.year ? `<span class="fact">${item.year}</span>` : "",
    rating ? `<span class="fact rating">★ ${rating}</span>` : "",
    item.runtime ? `<span class="fact">${item.runtime} ${t("common.minutes")}</span>` : "",
    item.seasons ? `<span class="fact">${item.seasons} ${t("title.seasons")}</span>` : "",
    ...(item.genres || []).slice(0, 3).map((genre) => `<span class="fact">${UI.esc(genre)}</span>`),
  ].filter(Boolean).join('<span class="sep"></span>');

  const playable = data.sources.find((source) => source.kind === "video" || source.kind === "embed");
  const primary = playable
    ? `<button class="btn btn-primary" data-action="play-source" data-url="${UI.attr(playable.url)}"
         data-kind="${UI.attr(playable.kind)}" data-poster="${UI.attr(playable.poster || item.poster || "")}"
         data-video="${UI.attr(playable.video_id || "")}"
         data-alts="${UI.attr((playable.alt_video_ids || []).join(","))}"
         data-fallback="${UI.attr(playable.fallback || playable.url)}">▶ ${t("hero.watch")}</button>`
    : `<button class="btn btn-primary" data-action="jump-sources">${t("title.watchOptions")}</button>`;

  const inSiteSources = data.sources.filter((source) => source.kind === "video" || source.kind === "embed");
  const outside = data.sources.filter((source) => !(source.kind === "video" || source.kind === "embed"));
  const freeOutside = outside.filter((source) => source.access === "free_no_account" || source.access === "free_ads");
  const paidOutside = outside.filter((source) => !(source.access === "free_no_account" || source.access === "free_ads"));
  const noInSite = data.sources.length && !inSiteSources.length
    ? `<div class="inline-note">${t("title.noInSite")}</div>`
    : "";
  const sources = data.sources.length
    ? `${noInSite}${inSiteSources.length
        ? `<div class="source-group"><h4>${t("title.watchHere")}</h4>${inSiteSources.map(sourceMarkup).join("")}</div>`
        : ""}
       ${freeOutside.length
        ? `<div class="source-group"><h4>${t("title.freeOptions")}</h4>
             <p class="muted small">${t("title.freeHint")}</p>
             ${freeOutside.map(sourceMarkup).join("")}</div>`
        : ""}
       ${paidOutside.length
        ? `<div class="source-group"><h4>${t("title.paidServices")}</h4>
             <p class="muted small">${t("title.paidHint")}</p>
             ${paidOutside.map(sourceMarkup).join("")}</div>`
        : ""}`
    : `<p class="muted">${t("title.noSources")}</p>`;

  const subtitles = data.subtitles.length
    ? `<div class="sub-list">${data.subtitles.map((sub) => `
        <div class="sub-item">
          <div>
            <div class="sub-lang">${UI.esc(sub.language_name || sub.language)}</div>
            <div class="sub-meta">${UI.esc(sub.release || "")}${sub.downloads ? ` · ${sub.downloads} ${t("title.downloads")}` : ""}</div>
          </div>
          <button class="btn btn-sm btn-ghost" data-action="download-sub" data-id="${UI.attr(sub.id)}">${t("title.download")}</button>
        </div>`).join("")}</div>`
    : `<p class="muted">${t("title.noSubtitles")}</p>`;

  const cast = (item.cast || []).length
    ? `<div class="panel"><h3>${t("title.cast")}</h3><div class="cast-strip">${item.cast.map((person) => `
        <div class="cast-item">
          <div class="cast-photo">${person.photo ? `<img src="${UI.attr(person.photo)}" alt="${UI.attr(person.name)}" loading="lazy">` : ""}</div>
          <div class="cast-name">${UI.esc(person.name)}</div>
          <div class="cast-role">${UI.esc(person.character || "")}</div>
        </div>`).join("")}</div></div>`
    : "";

  const details = [
    (item.directors || []).length ? `<div><dt>${t("title.director")}</dt><dd>${UI.esc(item.directors.join("، "))}</dd></div>` : "",
    item.status ? `<div><dt>${t("title.status")}</dt><dd>${UI.esc(item.status)}</dd></div>` : "",
    item.episodes ? `<div><dt>${t("title.episodes")}</dt><dd>${UI.esc(item.episodes)}</dd></div>` : "",
    item.year ? `<div><dt>${t("title.year")}</dt><dd>${UI.esc(item.year)}</dd></div>` : "",
  ].filter(Boolean).join("");

  const similar = (item.similar || []).length
    ? `<section class="section"><div class="section-head"><h2>${t("title.similar")}</h2></div>${UI.row(item.similar)}</section>`
    : "";

  return `
    <section class="title-hero">
      <div class="title-backdrop">${item.backdrop || item.poster
        ? `<picture>
             <source media="(min-width: 720px)" srcset="${UI.attr(item.backdrop || item.poster)}">
             <img src="${UI.attr(UI.small(item.backdrop || item.poster))}" alt="" width="342" height="192"
               fetchpriority="high" decoding="async">
           </picture>`
        : ""}</div>
      <div class="title-inner">
        <div class="title-poster">${item.poster
          ? `<picture>
               <source media="(min-width: 720px)" srcset="${UI.attr(item.poster)}">
               <img src="${UI.attr(UI.small(item.poster))}" alt="${UI.attr(item.title)}" width="185" height="278"
                 decoding="async" onerror="this.remove()">
             </picture>`
          : ""}</div>
        <div class="title-main">
          <h1 class="title-name" dir="auto">${UI.esc(item.title)}</h1>
          ${item.tagline ? `<p class="title-tagline" dir="auto">${UI.esc(item.tagline)}</p>` : ""}
          <div class="title-facts">${facts}</div>
          <p class="title-overview" dir="auto">${UI.esc(item.overview || "")}</p>
          <div class="title-actions">
            ${primary}
            <button class="btn ${inFav ? "btn-primary" : "btn-ghost"}" data-action="toggle-lib" data-list="favourites">♥ ${t("title.fav")}</button>
            <button class="btn ${inWatch ? "btn-primary" : "btn-ghost"}" data-action="toggle-lib" data-list="watchlist">＋ ${t("title.watchlist")}</button>
            ${item.trailer ? `<button class="btn btn-ghost" data-action="trailer" data-key="${UI.attr(item.trailer.key)}">▶ ${t("hero.trailer")}</button>` : ""}
            <button class="btn btn-ghost" data-action="copy-link">${t("title.copy")}</button>
          </div>
        </div>
      </div>
    </section>
    ${(data.notices || []).map(UI.notice).join("")}
    <div class="title-content">
      <div class="title-main-col">
        ${collectionMarkup(item.collection, item.id)}
        <div class="panel" id="sources">
          <h3>${t("title.sources")} <span class="count">${data.sources.length}</span></h3>
          <p class="muted small" style="margin:-10px 0 16px">${t("title.sourcesHint")}</p>
          ${sources}
        </div>
        ${cast}
      </div>
      <div class="title-side-col">
        <div class="panel">
          <h3>${t("title.subtitles")} <span class="count">${data.subtitles.length}</span></h3>
          ${subtitles}
        </div>
        ${details ? `<div class="panel"><h3>${t("title.details")}</h3><dl class="details-list">${details}</dl></div>` : ""}
      </div>
    </div>
    ${similar}`;
}

async function viewLibrary(params) {
  const tab = params.get("tab") === "watchlist" ? "watchlist" : "favourites";
  const data = await Api.library(tab);
  const items = data.items || [];
  const body = items.length
    ? `<div class="grid-cards">${items.map((item) => `
        <div style="position:relative">
          ${UI.card(item)}
          <button class="btn btn-sm btn-ghost" style="position:absolute;inset-block-start:8px;inset-inline-end:8px;z-index:2"
            data-action="lib-remove" data-type="${UI.attr(item.type)}" data-id="${UI.attr(item.id)}" data-list="${tab}">✕</button>
        </div>`).join("")}</div>`
    : UI.empty("♡", t("library.empty"), t("library.emptyHint"));
  return `
    <div class="page-head"><h1>${t("library.title")}</h1><p>${t("library.subtitle")}</p></div>
    <div class="tabs">
      <a class="tab ${tab === "favourites" ? "active" : ""}" href="#/library?tab=favourites">${t("library.favourites")}</a>
      <a class="tab ${tab === "watchlist" ? "active" : ""}" href="#/library?tab=watchlist">${t("library.watchlist")}</a>
    </div>
    ${body}`;
}

async function viewAddons() {
  const data = await Api.addons();
  const cards = data.addons.map((addon) => {
    const enabled = addon.enabled !== false;
    return `
      <div class="addon-card">
        <div class="addon-logo">${UI.esc((addon.name || "?").slice(0, 2).toUpperCase())}</div>
        <div class="addon-main">
          <div class="addon-name">
            ${UI.esc(addon.name)}
            <span class="tag ${enabled ? "on" : "off"}">${enabled ? t("addons.enabled") : t("addons.disabled")}</span>
            ${addon.builtin ? `<span class="tag">${t("addons.builtin")}</span>` : ""}
          </div>
          <p class="addon-desc" dir="auto">${UI.esc(addon.description || "")}</p>
          <div class="addon-desc small">${t("addons.resources")}: ${(addon.resources || []).join(" · ")}</div>
        </div>
        <div class="addon-actions">
          <button class="btn btn-sm btn-ghost" data-action="addon-toggle" data-id="${UI.attr(addon.id)}" data-enabled="${enabled}">
            ${enabled ? t("addons.disable") : t("addons.enable")}</button>
          ${addon.builtin ? "" : `<button class="btn btn-sm btn-ghost" data-action="addon-remove" data-id="${UI.attr(addon.id)}">${t("addons.remove")}</button>`}
        </div>
      </div>`;
  }).join("");
  return `
    <div class="page-head"><h1>${t("addons.title")}</h1><p>${t("addons.subtitle")}</p></div>
    <div class="panel">
      <h3>${t("addons.install")}</h3>
      <form class="install-box" id="addon-form">
        <input id="addon-url" type="url" required placeholder="${t("addons.urlPlaceholder")}">
        <button class="btn btn-primary" type="submit">${t("addons.install")}</button>
      </form>
      <p class="muted small">${t("addons.installHint")}</p>
    </div>
    <div class="card-list">${cards}</div>`;
}

async function viewSettings() {
  const meta = State.meta || (await Api.meta());
  State.meta = meta;
  const providers = Object.entries(meta.providers || {}).map(([name, info]) => {
    const purpose = info.purpose ? info.purpose[Lang.current] || info.purpose.en : "";
    const link = info.url
      ? `<a href="${UI.attr(info.url)}" target="_blank" rel="noopener">${t("settings.getKey")} ↗</a>`
      : "";
    return `
      <div class="provider-row">
        <span class="provider-dot ${info.configured ? "ok" : ""}"></span>
        <div class="provider-main">
          <div class="provider-name">${UI.esc(name)}</div>
          <div class="provider-purpose">${UI.esc(purpose)}</div>
        </div>
        <div style="text-align:end">
          <div class="small ${info.configured ? "" : "muted"}">${info.configured ? t("settings.configured") : t("settings.notConfigured")}</div>
          <div class="small">${link}</div>
        </div>
      </div>`;
  }).join("");
  const regions = (meta.regions || ["US"])
    .map((code) => `<option value="${code}" ${code === (localStorage.getItem("wdalsir.region") || "US") ? "selected" : ""}>${code}</option>`)
    .join("");
  return `
    <div class="page-head"><h1>${t("settings.title")}</h1><p>${t("settings.subtitle")}</p></div>
    ${meta.demo_mode ? `<div class="notice"><span>ℹ</span><div>${t("settings.demo")}</div></div>` : ""}
    <div class="panel">
      <h3>${t("settings.language")}</h3>
      <div class="tabs" style="margin:0">
        <button class="tab ${Lang.current === "ar" ? "active" : ""}" data-action="set-lang" data-lang="ar">العربية</button>
        <button class="tab ${Lang.current === "en" ? "active" : ""}" data-action="set-lang" data-lang="en">English</button>
      </div>
    </div>
    <div class="panel">
      <h3>${t("settings.region")}</h3>
      <select class="select" id="region-select">${regions}</select>
      <p class="muted small" style="margin:10px 0 0">${t("settings.regionHint")}</p>
    </div>
    <div class="panel"><h3>${t("settings.providers")}</h3>${providers}</div>
    <div class="panel">
      <h3>${t("settings.about")}</h3>
      <p class="muted small" style="line-height:1.9;margin:0">
        ${t("settings.version")}: ${UI.esc(meta.version)}<br>
        ${t("settings.addonsCount")}: ${(meta.addons || []).length}
      </p>
    </div>`;
}

/* ----------------------------------------------------------------- render */
async function render() {
  const token = ++State.token;
  const route = parseRoute();
  const view = document.getElementById("view");
  // A route change ends whatever was open: a playing video must not follow the
  // reader onto the next page.
  UI.closeModal();
  setActiveNav(route.name);
  if (State.heroTimer) {
    clearInterval(State.heroTimer);
    State.heroTimer = null;
  }
  view.innerHTML = UI.loading();
  scrollToTop();
  try {
    let html = "";
    switch (route.name) {
      case "home":
        html = await viewHome();
        break;
      case "movies":
      case "series":
      case "anime":
        html = await viewCatalog(TYPE_FOR_ROUTE[route.name], route.params);
        break;
      case "search":
        html = await viewSearch(route.params);
        break;
      case "title":
        html = await viewTitle(route.segments[1] || "movie", route.segments.slice(2).join("/"));
        break;
      case "library":
        html = await viewLibrary(route.params);
        break;
      case "addons":
        html = await viewAddons();
        break;
      case "settings":
        html = await viewSettings();
        break;
      default:
        html = UI.empty("🎬", t("common.notFound"), t("search.start"));
    }
    if (token !== State.token) return;
    view.innerHTML = html;
    hydrateImages(view);
    afterRender(route);
  } catch (error) {
    if (token !== State.token) return;
    view.innerHTML = `<div class="section">${UI.empty("⚠", t("common.error"), error.message || "")}
      <div style="text-align:center"><button class="btn btn-ghost" data-action="reload">${t("common.retry")}</button></div></div>`;
  }
}

function afterRender(route) {
  if (route.name === "home" && State.heroItems.length > 1) {
    State.heroTimer = setInterval(() => {
      State.heroIndex = (State.heroIndex + 1) % State.heroItems.length;
      const wrap = document.getElementById("hero-wrap");
      if (wrap) wrap.innerHTML = heroMarkup(State.heroItems[State.heroIndex]);
    }, 8000);
  }
  const genreSelect = document.getElementById("genre-select");
  if (genreSelect) {
    genreSelect.addEventListener("change", () => {
      const category = route.params.get("category") || "trending";
      const genre = genreSelect.value;
      location.hash = `#/${route.name}?category=${category}${genre ? `&genre=${encodeURIComponent(genre)}` : ""}`;
    });
  }
  const regionSelect = document.getElementById("region-select");
  if (regionSelect) {
    regionSelect.addEventListener("change", () => {
      localStorage.setItem("wdalsir.region", regionSelect.value);
      UI.toast(regionSelect.value);
    });
  }
  const addonForm = document.getElementById("addon-form");
  if (addonForm) {
    addonForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const input = document.getElementById("addon-url");
      const url = input.value.trim();
      if (!url) return;
      try {
        await Api.installAddon(url);
        UI.toast(t("addons.installed.ok"), "ok");
        render();
      } catch (error) {
        UI.toast(error.message, "err");
      }
    });
  }
  const loadMore = document.getElementById("load-more");
  if (loadMore && State.pager) {
    loadMore.addEventListener("click", async () => {
      loadMore.disabled = true;
      const next = State.pager.page + 1;
      try {
        const data = await Api.catalog(State.pager.type, {
          category: State.pager.category,
          genre: State.pager.genre,
          page: next,
        });
        const grid = document.getElementById("catalog-grid");
        if (grid && data.items.length) {
          grid.insertAdjacentHTML("beforeend", data.items.map(UI.card).join(""));
          hydrateImages(grid);
        }
        State.pager.page = data.page || next;
        State.pager.hasMore = !!data.has_more;
        if (!State.pager.hasMore) loadMore.remove();
      } catch (error) {
        UI.toast(error.message, "err");
      } finally {
        loadMore.disabled = false;
      }
    });
  }
}

/* ------------------------------------------------------------- lazy images */
/* Cards only ask for their artwork when they are about to be seen. Native lazy
   loading pulls a whole horizontal row at once, which is what a phone on a thin
   line cannot afford. */
const imageObserver = "IntersectionObserver" in window
  ? new IntersectionObserver(
      (entries, observer) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const img = entry.target;
          if (img.dataset.src) {
            img.src = img.dataset.src;
            delete img.dataset.src;
          }
          observer.unobserve(img);
        });
      },
      { rootMargin: "250px 0px", threshold: 0.01 }
    )
  : null;

function hydrateImages(root = document) {
  const images = root.querySelectorAll("img[data-src]");
  if (!imageObserver) {
    images.forEach((img) => {
      img.src = img.dataset.src;
      delete img.dataset.src;
    });
    return;
  }
  images.forEach((img) => imageObserver.observe(img));
}

/* ---------------------------------------------------------------- actions */
async function toggleLibrary(list, button) {
  const item = State.currentItem;
  if (!item) return;
  const active = button.classList.contains("btn-primary");
  try {
    if (active) {
      await Api.removeFromLibrary(item.type, item.id, list);
      button.classList.remove("btn-primary");
      button.classList.add("btn-ghost");
      UI.toast(list === "favourites" ? t("title.favRemoved") : t("title.watchRemoved"));
    } else {
      await Api.addToLibrary(item, list);
      button.classList.add("btn-primary");
      button.classList.remove("btn-ghost");
      UI.toast(list === "favourites" ? t("title.favAdded") : t("title.watchAdded"), "ok");
    }
  } catch (error) {
    UI.toast(error.message, "err");
  }
}

document.addEventListener("click", async (event) => {
  const trigger = event.target.closest("[data-action]");
  if (!trigger) return;
  const action = trigger.dataset.action;

  if (action === "close-modal") {
    if (event.target === trigger) UI.closeModal();
    return;
  }
  if (action === "toggle-lib") {
    event.preventDefault();
    toggleLibrary(trigger.dataset.list, trigger);
    return;
  }
  if (action === "trailer") {
    UI.modal(`<div class="player-frame">
        <iframe src="https://www.youtube.com/embed/${UI.attr(trigger.dataset.key)}?autoplay=1&rel=0"
          title="trailer" allow="accelerometer; autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe>
      </div>
      <button class="btn btn-ghost btn-sm" data-action="close-modal" style="margin-top:12px">✕</button>`);
    return;
  }
  if (action === "play-source") {
    openPlayer(trigger);
    return;
  }
  if (action === "jump-sources") {
    // A real button, not an anchor: "#sources" would be read by the hash router as a route.
    const panel = document.getElementById("sources");
    if (panel) panel.scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  if (action === "player-retry") {
    const video = document.getElementById("wd-player");
    if (video) {
      video.load();
      const started = video.play();
      if (started && started.catch) started.catch(() => {});
    }
    return;
  }
  if (action === "copy-link") {
    try {
      await navigator.clipboard.writeText(location.href);
      UI.toast(t("title.copied"), "ok");
    } catch (error) {
      UI.toast(location.href);
    }
    return;
  }
  if (action === "download-sub") {
    try {
      const data = await Api.subtitleLink(trigger.dataset.id);
      if (data.url) window.open(data.url, "_blank", "noopener");
    } catch (error) {
      UI.toast(error.message, "err");
    }
    return;
  }
  if (action === "lib-remove") {
    try {
      await Api.removeFromLibrary(trigger.dataset.type, trigger.dataset.id, trigger.dataset.list);
      render();
    } catch (error) {
      UI.toast(error.message, "err");
    }
    return;
  }
  if (action === "addon-toggle") {
    try {
      await Api.toggleAddon(trigger.dataset.id, trigger.dataset.enabled !== "true");
      render();
    } catch (error) {
      UI.toast(error.message, "err");
    }
    return;
  }
  if (action === "addon-remove") {
    try {
      await Api.removeAddon(trigger.dataset.id);
      UI.toast(t("addons.removed.ok"), "ok");
      render();
    } catch (error) {
      UI.toast(error.message, "err");
    }
    return;
  }
  if (action === "set-lang") {
    Lang.set(trigger.dataset.lang);
    State.meta = null;
    render();
    return;
  }
  if (action === "hero-dot") {
    State.heroIndex = Number(trigger.dataset.index) || 0;
    const wrap = document.getElementById("hero-wrap");
    if (wrap) wrap.innerHTML = heroMarkup(State.heroItems[State.heroIndex]);
    return;
  }
  if (action === "reload") {
    render();
  }
});

/* ------------------------------------------------------------------- boot */
document.getElementById("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const query = document.getElementById("search-input").value.trim();
  if (query) location.hash = `#/search?q=${encodeURIComponent(query)}`;
});

document.getElementById("lang-toggle").addEventListener("click", () => {
  Lang.set(Lang.current === "ar" ? "en" : "ar");
  State.meta = null;
  render();
});

window.addEventListener("hashchange", render);
window.addEventListener("DOMContentLoaded", () => {
  document.getElementById("year").textContent = new Date().getFullYear();
  Lang.set(Lang.current);
  render();
});
