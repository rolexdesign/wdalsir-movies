"""Catalogue browsing: home rows and the movies / series / anime sections."""

from flask import Blueprint, jsonify, request

from .helpers import lang, media_type, page_number, region, registry

bp = Blueprint("catalog", __name__, url_prefix="/api")

VALID_CATEGORIES = {
    "movie": {"trending", "popular", "top_rated", "upcoming", "now_playing", "recent"},
    "series": {"trending", "popular", "top_rated", "on_the_air"},
    "anime": {"trending", "popular", "top_rated"},
}


@bp.get("/catalog/<media_type_slug>")
def catalog(media_type_slug: str):
    kind = media_type(media_type_slug)
    category = (request.args.get("category") or "trending").strip().lower()
    if category not in VALID_CATEGORIES[kind]:
        category = "trending"
    genre = (request.args.get("genre") or "").strip() or None
    result = registry().catalog(
        kind, category, page=page_number(), genre=genre, lang=lang(), region=region()
    )
    payload = {"media_type": kind, "category": category, "genre": genre, **result}
    return jsonify(payload)


@bp.get("/home")
def home():
    """Everything the home screen needs, in one request."""
    rows = []
    registry_ = registry()
    # Lead with what is new and famous: trending, in cinemas, popular. Top-rated
    # classics and the public-domain shelf stay lower down and clearly labelled.
    for kind, categories in (
        ("movie", ["trending", "now_playing", "popular"]),
        ("series", ["trending", "on_the_air", "popular"]),
        ("anime", ["trending", "popular"]),
    ):
        for category in categories:
            result = registry_.catalog(kind, category, page=1, lang=lang(), region=region())
            if result["items"]:
                rows.append(
                    {
                        "key": f"{kind}:{category}",
                        "media_type": kind,
                        "category": category,
                        "addon": result.get("addon"),
                        "items": result["items"][:10],
                    }
                )
    free_row = None
    archive = registry_.get("org.wdalsir.archive")
    if archive:
        try:
            free = archive.catalog("movie", "popular", page=1, per_page=10)
        except Exception:  # pragma: no cover - defensive
            free = {"items": []}
        if free.get("items"):
            free_row = {
                "key": "archive:free",
                "media_type": "movie",
                "category": "free",
                "free": True,
                "addon": archive.id,
                "items": free["items"],
            }
            rows.append(free_row)

    return jsonify(
        {
            "rows": rows,
            "hero": rows[0]["items"][:5] if rows else [],
            "notice": next(
                (
                    result["notice"]
                    for result in (registry_.catalog(kind, "trending", lang=lang()) for kind in ("series",))
                    if result.get("notice")
                ),
                None,
            ),
        }
    )
