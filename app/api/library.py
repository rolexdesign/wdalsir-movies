"""My library: favourites and watchlist, stored per profile in SQLite."""

from flask import Blueprint, jsonify, request

from ..db import LISTS, library_add, library_items, library_remove
from .helpers import error, media_type, profile_id

bp = Blueprint("library", __name__, url_prefix="/api")


@bp.get("/library")
def library():
    pid = profile_id(create=True)
    list_name = (request.args.get("list") or "").strip().lower() or None
    if list_name and list_name not in LISTS:
        return error(400, "bad_list", f"list must be one of {LISTS}")
    items = library_items(pid, list_name)
    return jsonify(
        {
            "profile_id": pid,
            "list": list_name,
            "count": len(items),
            "items": items,
            "lists": {
                name: [i for i in items if i["list"] == name] if not list_name else []
                for name in LISTS
            },
        }
    )


@bp.post("/library")
def library_post():
    body = request.get_json(silent=True) or {}
    kind = media_type(body.get("type"))
    item_id = (body.get("id") or "").strip()
    list_name = (body.get("list") or "favourites").strip().lower()
    if not item_id:
        return error(400, "missing_id", "id is required")
    if list_name not in LISTS:
        return error(400, "bad_list", f"list must be one of {LISTS}")
    pid = profile_id(create=True)
    payload = body.get("item") or {"id": item_id, "type": kind}
    payload.pop("list", None)
    payload.pop("added_at", None)
    entry = library_add(pid, kind, item_id, list_name, payload)
    return jsonify({"ok": True, "profile_id": pid, "entry": entry}), 201


@bp.delete("/library/<media_type_slug>/<path:item_id>")
def library_delete(media_type_slug: str, item_id: str):
    pid = profile_id(create=True)
    list_name = (request.args.get("list") or "").strip().lower() or None
    if list_name and list_name not in LISTS:
        return error(400, "bad_list", f"list must be one of {LISTS}")
    removed = library_remove(pid, media_type(media_type_slug), item_id, list_name)
    return jsonify({"ok": True, "removed": removed})


@bp.get("/library/status")
def library_status():
    pid = profile_id()
    if not pid:
        return jsonify({"lists": []})
    kind = media_type(request.args.get("type"))
    item_id = (request.args.get("id") or "").strip()
    lists = [item["list"] for item in library_items(pid) if item["type"] == kind and item["id"] == item_id]
    return jsonify({"lists": lists})
