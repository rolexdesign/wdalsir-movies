"""Installed add-ons: list, install a Stremio-protocol add-on by URL, toggle, remove."""

from flask import Blueprint, current_app, jsonify, request

from ..db import addon_delete, addon_rows, addon_set_enabled, addon_upsert
from ..services.http import ProviderError, request_json
from .helpers import error, registry

bp = Blueprint("addons", __name__, url_prefix="/api")


@bp.get("/addons")
def addons():
    installed = {row["id"]: row for row in addon_rows()}
    out = []
    for addon in registry().enabled():
        manifest = addon.manifest()
        row = installed.get(addon.id)
        manifest["enabled"] = row["enabled"] if row else True
        manifest["builtin"] = addon.transport == "builtin"
        manifest["url"] = row["url"] if row else None
        out.append(manifest)
    return jsonify({"addons": out, "count": len(out)})


@bp.post("/addons/install")
def install():
    if not current_app.config.get("EXTERNAL_ADDONS", True):
        return error(403, "disabled", "External add-ons are disabled on this deployment")
    body = request.get_json(silent=True) or {}
    url = (body.get("url") or "").strip().rstrip("/")
    if not url.startswith("http"):
        return error(400, "bad_url", "Provide the add-on URL, starting with http")
    try:
        manifest = request_json("GET", f"{url}/manifest.json", "addon", timeout=10)
    except ProviderError as exc:
        return error(400, "addon_unreachable", f"Could not read the add-on manifest: {exc.message}")
    addon_id = manifest.get("id") or url
    addon_upsert(addon_id, "stremio", url, manifest, enabled=True)
    return jsonify({"ok": True, "addon": {"id": addon_id, "url": url, "manifest": manifest}}), 201


@bp.post("/addons/<path:addon_id>/toggle")
def toggle(addon_id: str):
    body = request.get_json(silent=True) or {}
    enabled = bool(body.get("enabled", True))
    if not addon_set_enabled(addon_id, enabled):
        return error(404, "not_found", "No such add-on is installed")
    return jsonify({"ok": True, "id": addon_id, "enabled": enabled})


@bp.delete("/addons/<path:addon_id>")
def remove(addon_id: str):
    removed = addon_delete(addon_id)
    if not removed:
        return error(404, "not_found", "Only installed external add-ons can be removed")
    return jsonify({"ok": True, "removed": removed})
