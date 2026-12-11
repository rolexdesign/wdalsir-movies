"""OpenSubtitles: Arabic and English subtitle search."""

from __future__ import annotations

import logging
import threading

from .cache import TTLCache
from .http import ProviderError, request_json

log = logging.getLogger(__name__)

API = "https://api.opensubtitles.com/api/v1"

LANGUAGE_NAMES = {
    "ar": "العربية", "en": "English", "fr": "Français", "es": "Español",
    "de": "Deutsch", "it": "Italiano", "tr": "Türkçe", "ru": "Русский",
    "hi": "हिन्दी", "fa": "فارسی", "ur": "اردو", "pt": "Português",
    "ja": "日本語", "ko": "한국어", "zh": "中文", "nl": "Nederlands",
    "sv": "Svenska", "pl": "Polski", "id": "Bahasa Indonesia",
}


class OpenSubtitlesClient:
    provider = "opensubtitles"

    def __init__(self, api_key: str = "", username: str = "", password: str = "",
                 timeout: float = 12, cache_ttl: int = 900):
        self.api_key = api_key
        self.username = username
        self.password = password
        self.timeout = timeout
        self.cache = TTLCache(ttl=cache_ttl)
        self._token: str | None = None
        self._lock = threading.Lock()

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    @property
    def can_download(self) -> bool:
        return bool(self.api_key and self.username and self.password)

    def _headers(self, authenticated: bool = False) -> dict:
        headers = {
            "Api-Key": self.api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "WdAlsirMovies v1.0",
        }
        if authenticated:
            token = self._login()
            if token:
                headers["Authorization"] = f"Bearer {token}"
        return headers

    def _login(self) -> str | None:
        if not self.can_download:
            return None
        with self._lock:
            if self._token:
                return self._token
            try:
                payload = request_json(
                    "POST", f"{API}/login", self.provider, timeout=self.timeout,
                    headers=self._headers(), json={"username": self.username, "password": self.password},
                )
            except ProviderError as exc:
                log.warning("OpenSubtitles login failed: %s", exc.message)
                return None
            self._token = payload.get("token")
            return self._token

    def search(self, media_type: str, tmdb_id: str | int, languages: str = "ar,en",
               season: int | None = None, episode: int | None = None) -> list[dict]:
        if not self.configured:
            raise ProviderError(
                self.provider,
                "OpenSubtitles is not configured. Set OPENSUBTITLES_API_KEY.",
                status=503,
                code="provider_not_configured",
            )
        params = {"languages": languages}
        if media_type == "movie":
            params.update({"tmdb_id": tmdb_id, "type": "movie"})
        else:
            params.update({"parent_tmdb_id": tmdb_id, "type": "episode"})
            if season:
                params["season_number"] = season
            if episode:
                params["episode_number"] = episode
        key = f"opensubs:{sorted(params.items())}"
        payload = self.cache.get_or_set(
            key,
            lambda: request_json("GET", f"{API}/subtitles", self.provider,
                                 timeout=self.timeout, params=params, headers=self._headers()),
        )
        out = []
        for row in payload.get("data", [])[:40]:
            attrs = row.get("attributes") or {}
            files = attrs.get("files") or []
            if not files:
                continue
            file_id = files[0].get("file_id")
            lang = (attrs.get("language") or "").lower()
            out.append(
                {
                    "addon": "org.wdalsir.opensubtitles",
                    "id": file_id,
                    "language": lang,
                    "language_name": LANGUAGE_NAMES.get(lang, lang.upper()),
                    "release": attrs.get("release"),
                    "downloads": attrs.get("download_count"),
                    "file_name": files[0].get("file_name"),
                    "download_url": f"/api/subtitles/{file_id}/download",
                    "provider": self.provider,
                }
            )
        return out

    def download_link(self, file_id: str | int) -> str:
        if not self.can_download:
            raise ProviderError(
                self.provider,
                "Subtitle downloads need OPENSUBTITLES_USERNAME and OPENSUBTITLES_PASSWORD.",
                status=503,
                code="provider_not_configured",
            )
        payload = request_json(
            "POST", f"{API}/download", self.provider, timeout=self.timeout,
            headers=self._headers(authenticated=True), json={"file_id": int(file_id), "sub_format": "srt"},
        )
        link = payload.get("link")
        if not link:
            raise ProviderError(self.provider, "OpenSubtitles did not return a download link")
        return link
