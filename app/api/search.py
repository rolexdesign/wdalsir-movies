"""Global search across movies, series and anime."""

from flask import Blueprint, jsonify, request

from .helpers import lang, page_number, registry

bp = Blueprint("search", __name__, url_prefix="/api")


@bp.get("/search")
def search():
    query = (request.args.get("q") or "").strip()
    kind = (request.args.get("type") or "all").strip().lower()
    if kind not in ("all", "movie", "series", "anime"):
        kind = "all"
    if not query:
        return jsonify({"query": "", "items": [], "page": 1, "has_more": False})
    result = registry().search(query, kind, page=page_number(), lang=lang())
    return jsonify({"query": query, "type": kind, **result})
