"""Build the provider clients once per application."""

from __future__ import annotations

from pathlib import Path

from .archive import ArchiveService
from .subtitles import OpenSubtitlesClient
from .tmdb import TMDBClient
from .watchmode import WatchmodeClient
from .youtube import YouTubeService

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def build_services(config) -> dict:
    return {
        "tmdb": TMDBClient(
            api_key=config.get("TMDB_API_KEY", ""),
            read_token=config.get("TMDB_READ_TOKEN", ""),
            timeout=config.get("HTTP_TIMEOUT", 12),
            cache_ttl=config.get("CACHE_TTL_SECONDS", 600),
        ),
        "watchmode": WatchmodeClient(
            api_key=config.get("WATCHMODE_API_KEY", ""),
            timeout=config.get("HTTP_TIMEOUT", 12),
            cache_ttl=config.get("CACHE_TTL_SECONDS", 600),
        ),
        "subtitles": OpenSubtitlesClient(
            api_key=config.get("OPENSUBTITLES_API_KEY", ""),
            username=config.get("OPENSUBTITLES_USERNAME", ""),
            password=config.get("OPENSUBTITLES_PASSWORD", ""),
            timeout=config.get("HTTP_TIMEOUT", 12),
            cache_ttl=config.get("CACHE_TTL_SECONDS", 600),
        ),
        "youtube": YouTubeService(
            timeout=config.get("HTTP_TIMEOUT", 12),
            cache_ttl=config.get("CACHE_TTL_SECONDS", 600) * 6,
        ),
        "archive": ArchiveService(
            data_path=DATA_DIR / "sample_catalogue.json",
            live_search=config.get("ARCHIVE_LIVE_SEARCH", False),
            timeout=config.get("HTTP_TIMEOUT", 12),
            cache_ttl=config.get("CACHE_TTL_SECONDS", 600),
        ),
    }
