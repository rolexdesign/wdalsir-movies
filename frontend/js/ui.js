/* Small rendering helpers: cards, rows, states, toasts and the modal. */
const Net = {
  /* Phones on a thin line (or with data saver on) get the next size down. */
  small: (() => {
    try {
      const c = navigator.connection || {};
      return !!c.saveData || /(^|-)2g$|^3g$/.test(String(c.effectiveType || ""));
    } catch (error) {
      return false;
    }
  })(),
  pick(url) {
    return Net.small ? UI.small(url) : url;
  },
};

const UI = {
  esc(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  },

  attr(value) { return UI.esc(value); },

  /* The same artwork at the next size down, for phones. */
  small(url) {
    return String(url || "")
      .replace("/img/tmdb/w780/", "/img/tmdb/w342/")
      .replace("/img/tmdb/w500/", "/img/tmdb/w185/")
      .replace("/img/tmdb/w342/", "/img/tmdb/w185/");
  },

  mediaLabel(type) { return t(`media.${type || "movie"}`); },

  rating(value) {
    const number = Number(value);
    return number > 0 ? number.toFixed(1) : null;
  },

  card(item) {
    const href = `#/title/${item.type || "movie"}/${encodeURIComponent(item.id)}`;
    const rating = UI.rating(item.rating);
    const genres = (item.genres || []).slice(0, 2).join(" · ");
    const sub = [item.year, genres].filter(Boolean).join(" · ");
    return `
      <a class="card" href="${href}" data-card-id="${UI.attr(item.id)}">
        <div class="card-poster">
          <div class="poster-fallback" aria-hidden="true"><span>${UI.esc(item.title)}</span></div>
          ${item.poster ? `<img class="card-img" src="${UI.attr(Net.pick(item.poster))}" alt="${UI.attr(item.title)}"
              width="342" height="513" loading="lazy" decoding="async"
              onload="this.classList.add('is-loaded')" onerror="this.remove()">` : ""}
          ${rating ? `<span class="card-rating">★ ${rating}</span>` : ""}
          <span class="card-type">${UI.mediaLabel(item.type)}</span>
          <div class="card-play"><span>▶</span></div>
        </div>
        <div class="card-body">
          <h3 class="card-title" dir="auto">${UI.esc(item.title)}</h3>
          <div class="card-sub">${UI.esc(sub)}</div>
        </div>
      </a>`;
  },

  grid(items) {
    if (!items || !items.length) return "";
    return `<div class="grid-cards">${items.map(UI.card).join("")}</div>`;
  },

  row(items) {
    if (!items || !items.length) return "";
    return `<div class="row-scroller"><div class="row-track">${items.map(UI.card).join("")}</div></div>`;
  },

  skeletons(count = 12) {
    return `<div class="skeleton-row">${Array.from({ length: count })
      .map(() => '<div class="skeleton skeleton-card"></div>')
      .join("")}</div>`;
  },

  loading() {
    return `
      <div class="section"><div class="skeleton" style="height:300px;border-radius:24px"></div></div>
      <div class="section"><div class="skeleton" style="height:22px;width:180px;margin-bottom:16px"></div>${UI.skeletons(8)}</div>`;
  },

  empty(icon, title, text) {
    return `<div class="empty"><div class="empty-icon">${icon}</div><h3>${UI.esc(title)}</h3><p>${UI.esc(text)}</p></div>`;
  },

  notice(notice) {
    if (!notice) return "";
    const message = typeof notice.message === "object" ? notice.message[Lang.current] || notice.message.en : notice.message;
    const link = notice.url
      ? `<a href="${UI.attr(notice.url)}" target="_blank" rel="noopener">${t("notice.getKey")}</a>`
      : "";
    return `<div class="notice"><span>⚠</span><div>${UI.esc(message || "")} ${link}</div></div>`;
  },

  toast(message, type = "") {
    const root = document.getElementById("toast-root");
    const node = document.createElement("div");
    node.className = `toast ${type}`;
    node.textContent = message;
    root.appendChild(node);
    setTimeout(() => node.remove(), 3200);
  },

  modal(html) {
    const root = document.getElementById("modal-root");
    root.innerHTML = `
      <div class="modal-backdrop" data-action="close-modal" style="position:fixed;inset:0;z-index:90;background:rgba(4,4,7,.86);display:grid;place-items:center;padding:20px;backdrop-filter:blur(6px)">
        <div class="modal-body" style="width:min(960px,100%);position:relative">${html}</div>
      </div>`;
  },

  closeModal() { document.getElementById("modal-root").innerHTML = ""; },
};
