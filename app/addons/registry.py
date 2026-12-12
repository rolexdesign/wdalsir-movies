"""Registry: the single place the API asks for catalogues, metadata, streams and subtitles."""

from __future__ import annotations

import logging

from flask import current_app

from ..db import addon_rows
from ..services.http import ProviderError
from .base import Addon
from .builtin import ArchiveAddon, OpenSubtitlesAddon, TMDBAddon, WatchmodeAddon
from .stremio import StremioAddon

log = logging.getLogger(__name__)

DEFAULT_CATALOGS = {
    "movie": ["trending", "popular", "top_rated", "upcoming", "now_playing"],
    "series": ["trending", "popular", "top_rated", "on_the_air"],
    "anime": ["trending", "popular", "top_rated"],
}


class AddonRegistry:
    def __init__(self, addons: list[Addon], config):
        self.addons = addons
        self.config = config

    # --- introspection -------------------------------------------------
    def enabled(self) -> list[Addon]:
        return sorted(self.addons, key=lambda a: a.priority)

    def get(self, addon_id: str) -> Addon | None:
        for addon in self.addons:
            if addon.id == addon_id:
                return addon
        return None

    def manifests(self) -> list[dict]:
        return [addon.manifest() for addon in self.enabled()]

    def for_resource(self, resource: str, media_type: str) -> list[Addon]:
        return [a for a in self.enabled() if a.supports(resource, media_type)]

    # --- notices -------------------------------------------------------
    def _missing_provider_notice(self, media_type: str) -> dict | None:
        tmdb = self.config.get("TMDB_API_KEY") or self.config.get("TMDB_READ_TOKEN")
        if tmdb or media_type == "movie":
            return None
        docs = self.config.get("PROVIDER_DOCS", {}).get("tmdb", {})
        return {
            "code": "provider_not_configured",
            "provider": "tmdb",
            "env": docs.get("env", "TMDB_API_KEY"),
            "url": docs.get("url"),
            "message": {
                "ar": "قسم المسلسلات والأنمي محتاج مفتاح TMDB. الأفلام شغالة من غير مفتاح.",
                "en": "Series and anime need a TMDB API key. Movies work without one.",
            },
        }

    # --- catalogues ----------------------------------------------------
    def catalog(self, media_type: str, catalog_id: str = "trending", page: int = 1,
                genre: str | None = None, lang: str | None = None,
                region: str | None = None) -> dict:
        per_page = self.config.get("CATALOG_PAGE_SIZE", 24)
        for addon in self.for_resource("catalog", media_type):
            try:
                result = addon.catalog(
                    media_type, catalog_id, page=page, genre=genre, lang=lang,
                    region=region, per_page=per_page,
                )
            except ProviderError as exc:
                log.info("catalog addon %s failed: %s", addon.id, exc.message)
                continue
            except Exception:  # pragma: no cover - defensive
                log.exception("catalog addon %s crashed", addon.id)
                continue
            if result.get("items"):
                return {
                    "items": result["items"][:per_page],
                    "page": result.get("page", page),
                    "has_more": result.get("has_more", False),
                    "addon": addon.id,
                }
        return {"items": [], "page": page, "has_more": False, "addon": None,
                "notice": self._missing_provider_notice(media_type)}

    def search(self, query: str, media_type: str = "all", page: int = 1, lang: str | None = None) -> dict:
        query = (query or "").strip()
        if not query:
            return {"items": [], "page": page, "has_more": False}
        items: list[dict] = []
        has_more = False
        used: list[str] = []
        tmdb = self.get("org.wdalsir.tmdb")
        if tmdb and tmdb.client.configured:
            try:
                result = tmdb.client.search(query, media_type, page=page, lang=lang)
                items.extend(result["items"])
                has_more = result.get("has_more", False)
                used.append(tmdb.id)
            except ProviderError as exc:
                log.info("tmdb search failed: %s", exc.message)
        if media_type in ("all", "movie"):
            archive = self.get("org.wdalsir.archive")
            if archive:
                result = archive.catalog("movie", "popular", page=1, per_page=40, query=query)
                items.extend(result["items"])
                result_live = archive.service.search_live(query)
                items.extend(result_live)
                if result["items"] or result_live:
                    used.append(archive.id)
        seen, deduped = set(), []
        for item in items:
            key = (item.get("title") or "").lower(), item.get("year")
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
        return {"items": deduped, "page": page, "has_more": has_more, "addons": used}

    # --- metadata ------------------------------------------------------
    def meta(self, media_type: str, item_id: str, lang: str | None = None) -> dict | None:
        candidates = [a for a in self.for_resource("meta", media_type) if a.matches_id(item_id)]
        candidates.sort(key=lambda a: 0 if a.id_prefixes else 1)
        for addon in candidates:
            try:
                result = addon.meta(media_type, item_id, lang=lang)
            except ProviderError as exc:
                log.info("meta addon %s failed: %s", addon.id, exc.message)
                continue
            except Exception:  # pragma: no cover
                log.exception("meta addon %s crashed", addon.id)
                continue
            if result:
                result.setdefault("type", media_type)
                result["addon"] = addon.id
                return result
        return None

    # --- streams and subtitles ----------------------------------------
    def streams(self, media_type: str, item_id: str, region: str | None = None) -> list[dict]:
        out: list[dict] = []
        for addon in self.for_resource("stream", media_type):
            try:
                out.extend(addon.streams(media_type, item_id, region=region))
            except ProviderError as exc:
                log.info("stream addon %s failed: %s", addon.id, exc.message)
            except Exception:  # pragma: no cover
                log.exception("stream addon %s crashed", addon.id)
        order = {"video": 0, "embed": 1, "link": 2}
        out.sort(key=lambda s: order.get(s.get("kind"), 9))
        return out

    def subtitles(self, media_type: str, item_id: str, languages: str = "ar,en",
                  season: int | None = None, episode: int | None = None) -> list[dict]:
        out: list[dict] = []
        for addon in self.for_resource("subtitles", media_type):
            try:
                out.extend(addon.subtitles(media_type, item_id, languages=languages,
                                           season=season, episode=episode))
            except ProviderError as exc:
                log.info("subtitle addon %s failed: %s", addon.id, exc.message)
            except Exception:  # pragma: no cover
                log.exception("subtitle addon %s crashed", addon.id)
        return out

    # --- status --------------------------------------------------------
    def provider_status(self) -> dict:
        docs = self.config.get("PROVIDER_DOCS", {})
        status = {}
        for name, service_key in (
            ("tmdb", "tmdb"), ("watchmode", "watchmode"),
            ("opensubtitles", "subtitles"), ("archive", "archive"),
        ):
            service = current_app.extensions["services"][service_key]
            status[name] = {
                "configured": bool(getattr(service, "configured", True)),
                "env": (docs.get(name) or {}).get("env"),
                "url": (docs.get(name) or {}).get("url"),
                "free": (docs.get(name) or {}).get("free", True),
                "purpose": (docs.get(name) or {}).get("purpose"),
            }
        return status


def build_registry() -> AddonRegistry:
    """Create a registry for the current request, including installed external add-ons."""
    services = current_app.extensions["services"]
    config = current_app.config
    addons: list[Addon] = [
        TMDBAddon(services["tmdb"]),
        ArchiveAddon(services["archive"]),
        WatchmodeAddon(services["watchmode"]),
        OpenSubtitlesAddon(services["subtitles"]),
    ]
    if config.get("EXTERNAL_ADDONS", True):
        for row in addon_rows():
            if not row["enabled"] or row["transport"] != "stremio" or not row["url"]:
                continue
            addons.append(StremioAddon(row["url"], row["manifest"]))
    return AddonRegistry(addons, config)
