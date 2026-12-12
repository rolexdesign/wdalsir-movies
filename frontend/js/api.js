/* Thin wrapper over the JSON API. One place for headers, language and errors. */
const Api = (() => {
  const profileKey = "wdalsir.profile";

  function profileId() {
    return localStorage.getItem(profileKey) || "";
  }

  function rememberProfile(id) {
    if (id) localStorage.setItem(profileKey, id);
  }

  async function request(path, options = {}) {
    const { method = "GET", body, params } = options;
    const url = new URL(`/api${path}`, window.location.origin);
    url.searchParams.set("lang", Lang.current);
    const savedRegion = localStorage.getItem("wdalsir.region");
    if (savedRegion) url.searchParams.set("region", savedRegion);
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, value);
      });
    }
    const headers = { Accept: "application/json" };
    const pid = profileId();
    if (pid) headers["X-Profile-Id"] = pid;
    if (body) headers["Content-Type"] = "application/json";

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 20000);
    let response;
    try {
      response = await fetch(url, { method, headers, body: body ? JSON.stringify(body) : undefined, signal: controller.signal });
    } catch (error) {
      throw new Error(error && error.name === "AbortError" ? t("toast.timeout") : t("toast.offline"));
    } finally {
      clearTimeout(timer);
    }

    let payload = null;
    try { payload = await response.json(); } catch (error) { payload = null; }
    if (payload && payload.profile_id) rememberProfile(payload.profile_id);
    if (!response.ok) {
      const message = (payload && (payload.message || (payload.notice && payload.notice.message))) || t("toast.error");
      const failure = new Error(typeof message === "string" ? message : message[Lang.current] || t("toast.error"));
      failure.status = response.status;
      failure.payload = payload;
      throw failure;
    }
    return payload;
  }

  return {
    profileId,
    rememberProfile,
    get: (path, params) => request(path, { params }),
    post: (path, body) => request(path, { method: "POST", body }),
    del: (path, params) => request(path, { method: "DELETE", params }),
    health: () => request("/health"),
    meta: () => request("/meta"),
    home: () => request("/home"),
    catalog: (type, params) => request(`/catalog/${type}`, params),
    genres: (type) => request(`/genres/${type}`),
    search: (q, type = "all") => request("/search", { q, type }),
    title: (type, id, params) => request(`/title/${type}/${encodeURIComponent(id)}`, params),
    library: (list) => request("/library", { list }),
    addToLibrary: (item, list) => request("/library", { method: "POST", body: { type: item.type, id: item.id, list, item } }),
    removeFromLibrary: (type, id, list) => request(`/library/${type}/${encodeURIComponent(id)}`, { method: "DELETE", params: { list } }),
    libraryStatus: (type, id) => request("/library/status", { type, id }),
    addons: () => request("/addons"),
    installAddon: (url) => request("/addons/install", { method: "POST", body: { url } }),
    toggleAddon: (id, enabled) => request(`/addons/${encodeURIComponent(id)}/toggle`, { method: "POST", body: { enabled } }),
    removeAddon: (id) => request(`/addons/${encodeURIComponent(id)}`, { method: "DELETE" }),
    subtitleLink: (fileId) => request(`/subtitles/${fileId}/download`),
  };
})();
