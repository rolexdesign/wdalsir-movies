"""Application configuration, loaded from environment variables (and an optional .env file)."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Small .env reader so the project runs without extra dependencies."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Default configuration. Every value can be overridden with an env var."""

    APP_NAME = "WdAlsir Movies"
    APP_TAGLINE = "عالم المشاهدة بين يديك."
    VERSION = "1.0.0"

    SECRET_KEY = os.environ.get("SECRET_KEY", "wdalsir-dev-secret-change-me")

    # --- providers -----------------------------------------------------
    TMDB_API_KEY = os.environ.get("TMDB_API_KEY", "").strip()
    TMDB_READ_TOKEN = os.environ.get("TMDB_READ_TOKEN", "").strip()
    WATCHMODE_API_KEY = os.environ.get("WATCHMODE_API_KEY", "").strip()
    OPENSUBTITLES_API_KEY = os.environ.get("OPENSUBTITLES_API_KEY", "").strip()
    OPENSUBTITLES_USERNAME = os.environ.get("OPENSUBTITLES_USERNAME", "").strip()
    OPENSUBTITLES_PASSWORD = os.environ.get("OPENSUBTITLES_PASSWORD", "").strip()

    # --- defaults ------------------------------------------------------
    DEFAULT_LANGUAGE = os.environ.get("DEFAULT_LANGUAGE", "ar")
    DEFAULT_REGION = os.environ.get("DEFAULT_REGION", "US")
    # Where the audience actually is: watch sources are looked up here first.
    WATCH_REGION = os.environ.get("WATCH_REGION", "EG")

    # --- storage -------------------------------------------------------
    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH", str(BASE_DIR / "data" / "wdalsir.sqlite3")
    )

    # --- behaviour -----------------------------------------------------
    HTTP_TIMEOUT = float(os.environ.get("HTTP_TIMEOUT", "12"))
    CACHE_TTL_SECONDS = int(os.environ.get("CACHE_TTL_SECONDS", "600"))
    CATALOG_PAGE_SIZE = int(os.environ.get("CATALOG_PAGE_SIZE", "24"))
    # Live archive.org search on top of the bundled demo catalogue.
    ARCHIVE_LIVE_SEARCH = _bool("ARCHIVE_LIVE_SEARCH", False)
    # Allow adding external Stremio-protocol add-ons by URL.
    EXTERNAL_ADDONS = _bool("EXTERNAL_ADDONS", True)
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")

    # Metadata shown in the UI for "where do I get a key" hints.
    PROVIDER_DOCS = {
        "tmdb": {
            "env": "TMDB_API_KEY",
            "url": "https://www.themoviedb.org/settings/api",
            "free": True,
            "purpose": {
                "ar": "بيانات الأفلام والمسلسلات والأنمي والصور والتريلرات",
                "en": "Films, series and anime metadata, images and trailers",
            },
        },
        "watchmode": {
            "env": "WATCHMODE_API_KEY",
            "url": "https://api.watchmode.com/signup",
            "free": True,
            "purpose": {
                "ar": "منصات المشاهدة القانونية والروابط الرسمية لكل عنوان",
                "en": "Legal streaming services and official watch links per title",
            },
        },
        "opensubtitles": {
            "env": "OPENSUBTITLES_API_KEY",
            "url": "https://www.opensubtitles.com/en/consumers",
            "free": True,
            "purpose": {
                "ar": "بحث الترجمة العربية والإنجليزية",
                "en": "Arabic and English subtitle search",
            },
        },
        "archive": {
            "env": None,
            "url": "https://archive.org/advancedsearch.php",
            "free": True,
            "purpose": {
                "ar": "أفلام متاحة قانونياً للمشاهدة داخل المنصة",
                "en": "Films that can legally be played inside the platform",
            },
        },
    }
