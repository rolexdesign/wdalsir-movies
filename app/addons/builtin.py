"""Built-in add-ons, one per external service."""

from __future__ import annotations

from ..services.archive import ArchiveService
from ..services.subtitles import OpenSubtitlesClient
from ..services.tmdb import TMDBClient
from ..services.watchmode import WatchmodeClient
from .base import Addon


class TMDBAddon(Addon):
    id = "org.wdalsir.tmdb"
    name = "TMDB"
    description = "Film, series and anime catalogue with posters, ratings, cast and trailers."
    resources = ("catalog", "meta")
    id_prefixes = ("tmdb:",)
    priority = 10

    def __init__(self, client: TMDBClient):
        self.client = client

    def catalog(self, media_type: str, catalog_id: str, **params) -> dict:
        return self.client.catalog(
            media_type,
            category=catalog_id,
            page=int(params.get("page", 1)),
            genre=params.get("genre"),
            lang=params.get("lang"),
            region=params.get("region"),
        )

    def meta(self, media_type: str, item_id: str, **params) -> dict | None:
        tmdb_id = item_id.split(":", 1)[1]
        return self.client.details(media_type, tmdb_id, lang=params.get("lang"))


class ArchiveAddon(Addon):
    id = "org.wdalsir.archive"
    name = "Internet Archive"
    description = "Public-domain films that can be watched inside the platform."
    resources = ("catalog", "meta", "stream")
    id_prefixes = ("archive:",)
    types = ("movie",)
    priority = 20

    def __init__(self, service: ArchiveService):
        self.service = service

    def catalog(self, media_type: str, catalog_id: str, **params) -> dict:
        return self.service.catalog(
            category=catalog_id,
            page=int(params.get("page", 1)),
            per_page=int(params.get("per_page", 24)),
            genre=params.get("genre"),
            query=params.get("query"),
        )

    def meta(self, media_type: str, item_id: str, **params) -> dict | None:
        return self.service.meta(item_id)

    def streams(self, media_type: str, item_id: str, **params) -> list[dict]:
        if not item_id.startswith("archive:"):
            return []
        return self.service.streams(item_id)

    def match_title(self, title: str | None, year: int | None) -> dict | None:
        """A public-domain copy of this exact film, when one exists."""
        return self.service.match_title(title, year)


class WatchmodeAddon(Addon):
    id = "org.wdalsir.watchmode"
    name = "Watchmode"
    description = "Legal streaming services and official watch links for each title."
    resources = ("stream",)
    priority = 30

    def __init__(self, client: WatchmodeClient):
        self.client = client

    def streams(self, media_type: str, item_id: str, **params) -> list[dict]:
        if not item_id.startswith("tmdb:"):
            return []
        tmdb_id = item_id.split(":", 1)[1]
        return self.client.sources(media_type, tmdb_id, region=params.get("region") or "US")


class OpenSubtitlesAddon(Addon):
    id = "org.wdalsir.opensubtitles"
    name = "OpenSubtitles"
    description = "Arabic and English subtitles."
    resources = ("subtitles",)
    priority = 30

    def __init__(self, client: OpenSubtitlesClient):
        self.client = client

    def subtitles(self, media_type: str, item_id: str, **params) -> list[dict]:
        if not item_id.startswith("tmdb:"):
            return []
        tmdb_id = item_id.split(":", 1)[1]
        return self.client.search(
            media_type,
            tmdb_id,
            languages=params.get("languages") or "ar,en",
            season=params.get("season"),
            episode=params.get("episode"),
        )
