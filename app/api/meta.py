"""Health, configuration and discovery metadata."""

from flask import Blueprint, current_app, jsonify

from ..db import addon_rows
from .helpers import LANGUAGES, MEDIA_TYPES, REGIONS, lang, media_type, profile_id, registry

bp = Blueprint("meta", __name__, url_prefix="/api")

CATALOGS = {
    "movie": ["trending", "popular", "top_rated", "upcoming", "now_playing"],
    "series": ["trending", "popular", "top_rated", "on_the_air"],
    "anime": ["trending", "popular", "top_rated"],
}


@bp.get("/health")
def health():
    services = registry().provider_status()
    return jsonify(
        {
            "status": "ok",
            "app": "WdAlsir Movies",
            "demo_mode": not services["tmdb"]["configured"],
            "providers": {name: info["configured"] for name, info in services.items()},
        }
    )


@bp.get("/meta")
def meta():
    providers = registry().provider_status()
    installed = {row["id"]: row for row in addon_rows()}
    addons = []
    for addon in registry().enabled():
        manifest = addon.manifest()
        row = installed.get(addon.id)
        manifest["enabled"] = row["enabled"] if row else True
        manifest["builtin"] = addon.transport == "builtin"
        addons.append(manifest)
    return jsonify(
        {
            "app": "WdAlsir Movies",
            "tagline": {"ar": "عالم المشاهدة بين يديك.", "en": "Your world of watching, in your hands."},
            "version": "1.0.0",
            "media_types": list(MEDIA_TYPES),
            "languages": list(LANGUAGES),
            "regions": REGIONS,
            "catalogs": CATALOGS,
            "providers": providers,
            "addons": addons,
            "demo_mode": not providers["tmdb"]["configured"],
            "external_addons": True,
        }
    )


@bp.get("/profile")
def profile():
    pid = profile_id(create=True)
    return jsonify({"id": pid, "lang": lang()})


@bp.get("/genres/<media_type_slug>")
def genres(media_type_slug: str):
    kind = media_type(media_type_slug)
    services = current_app.extensions["services"]
    if services["tmdb"].configured:
        rows = services["tmdb"].genres(kind, lang())
        return jsonify({"genres": [{"id": str(g["id"]), "name": g["name"]} for g in rows]})
    names = services["archive"].genres()
    return jsonify({"genres": [{"id": name, "name": name} for name in names]})
