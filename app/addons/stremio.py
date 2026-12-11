"""Adapter that speaks the Stremio add-on protocol, so community add-ons can be
installed by URL without touching the platform code."""

from __future__ import annotations

import logging

from ..services.http import ProviderError, request_json
from .base import Addon

log = logging.getLogger(__name__)

TYPE_MAP = {"movie": "movie", "series": "series", "anime": "series"}


class StremioAddon(Addon):
    transport = "stremio"
    priority = 40

    def __init__(self, url: str, manifest: dict | None = None, timeout: float = 12):
        self.url = url.rstrip("/")
        self.timeout = timeout
        self._manifest = manifest or {}
        self.id = self._manifest.get("id") or f"external:{self.url}"
        self.name = self._manifest.get("name") or self.url
        self.description = self._manifest.get("description") or ""
        self.version = self._manifest.get("version") or "0.0.0"
        self._load_capabilities()

    def _load_capabilities(self) -> None:
        raw_resources = self._manifest.get("resources") or []
        resources, prefixes = [], []
        for entry in raw_resources:
            if isinstance(entry, str):
                resources.append(entry)
            elif isinstance(entry, dict) and entry.get("name"):
                resources.append(entry["name"])
                prefixes.extend(entry.get("idPrefixes") or [])
        self.resources = tuple(r for r in resources if r in ("catalog", "meta", "stream", "subtitles"))
        self.id_prefixes = tuple(prefixes)
        types = self._manifest.get("types")
        if not types:
            types = [c.get("type") for c in self._manifest.get("catalogs", []) if c.get("type")]
        self.types = tuple(dict.fromkeys(t for t in types if t in ("movie", "series"))) or ("movie", "series")

    def manifest(self) -> dict:
        payload = dict(self._manifest)
        payload.setdefault("id", self.id)
        payload.setdefault("name", self.name)
        payload["transport"] = self.transport
        payload["url"] = self.url
        return payload

    def _get(self, path: str):
        return request_json("GET", f"{self.url}/{path}", self.id, timeout=self.timeout)

    def catalog(self, media_type: str, catalog_id: str, **params) -> dict:
        stremio_type = TYPE_MAP.get(media_type, "movie")
        extra = ""
        if params.get("query"):
            extra = f"/search={params['query']}"
        elif params.get("genre"):
            extra = f"/genre={params['genre']}"
        elif int(params.get("page", 1)) > 1:
            extra = f"/skip={(int(params.get('page', 1)) - 1) * 24}"
        try:
            payload = self._get(f"catalog/{stremio_type}/{catalog_id}{extra}.json")
        except ProviderError as exc:
            log.info("add-on %s catalog failed: %s", self.id, exc.message)
            return {"items": [], "page": 1, "has_more": False}
        items = []
        for meta in payload.get("metas", []):
            items.append(
                {
                    "id": meta.get("id"),
                    "type": media_type,
                    "title": meta.get("name"),
                    "year": meta.get("releaseInfo") and int(str(meta["releaseInfo"])[:4] or 0) or None,
                    "rating": meta.get("imdbRating"),
                    "genres": meta.get("genres") or [],
                    "overview": meta.get("description") or "",
                    "poster": meta.get("poster"),
                    "backdrop": meta.get("background") or meta.get("poster"),
                    "provider": self.id,
                }
            )
        return {"items": items, "page": int(params.get("page", 1)), "has_more": bool(items)}

    def meta(self, media_type: str, item_id: str, **params) -> dict | None:
        stremio_type = TYPE_MAP.get(media_type, "movie")
        try:
            payload = self._get(f"meta/{stremio_type}/{item_id}.json")
        except ProviderError:
            return None
        meta = payload.get("meta") or {}
        return {
            "id": meta.get("id", item_id),
            "type": media_type,
            "title": meta.get("name"),
            "year": meta.get("year"),
            "rating": meta.get("imdbRating"),
            "genres": meta.get("genres") or [],
            "overview": meta.get("description") or "",
            "poster": meta.get("poster"),
            "backdrop": meta.get("background") or meta.get("poster"),
            "cast": [{"name": c} for c in (meta.get("cast") or [])],
            "directors": meta.get("director") or [],
            "provider": self.id,
        }

    def streams(self, media_type: str, item_id: str, **params) -> list[dict]:
        stremio_type = TYPE_MAP.get(media_type, "movie")
        try:
            payload = self._get(f"stream/{stremio_type}/{item_id}.json")
        except ProviderError:
            return []
        out = []
        for stream in payload.get("streams", [])[:20]:
            url = stream.get("url") or (stream.get("externalUrl"))
            if not url:
                continue
            out.append(
                {
                    "addon": self.id,
                    "name": stream.get("name") or self.name,
                    "kind": "link",
                    "url": url,
                    "label": stream.get("title"),
                    "official": False,
                }
            )
        return out

    def subtitles(self, media_type: str, item_id: str, **params) -> list[dict]:
        stremio_type = TYPE_MAP.get(media_type, "movie")
        try:
            payload = self._get(f"subtitles/{stremio_type}/{item_id}/videoHash=.json")
        except ProviderError:
            return []
        out = []
        for sub in payload.get("subtitles", [])[:40]:
            if not sub.get("url"):
                continue
            out.append(
                {
                    "addon": self.id,
                    "id": f"{self.id}:{sub.get('id', '')}",
                    "language": (sub.get("lang") or "").lower(),
                    "language_name": sub.get("lang") or "",
                    "release": sub.get("id"),
                    "download_url": sub.get("url"),
                    "provider": self.id,
                }
            )
        return out
