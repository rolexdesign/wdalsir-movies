"""Shared helpers for API blueprints."""

from __future__ import annotations

import uuid

from flask import current_app, g, jsonify, request

from ..addons import build_registry
from ..db import ensure_profile

MEDIA_TYPES = ("movie", "series", "anime")
LANGUAGES = ("ar", "en")
REGIONS = ["US", "GB", "SA", "AE", "EG", "SD", "FR", "DE", "IN", "TR", "CA", "AU"]


def media_type(value: str | None, default: str = "movie") -> str:
    value = (value or default).strip().lower()
    return value if value in MEDIA_TYPES else default


def lang() -> str:
    value = (request.args.get("lang") or "").strip().lower()
    if value in LANGUAGES:
        return value
    cookie = (request.cookies.get("wdalsir_lang") or "").strip().lower()
    if cookie in LANGUAGES:
        return cookie
    return current_app.config.get("DEFAULT_LANGUAGE", "ar")


def region() -> str:
    """Where the viewer is, for watch availability. WATCH_REGION wins over the
    generic default so the country can change without touching anything else."""
    value = (request.args.get("region") or "").strip().upper()
    return (
        value
        or current_app.config.get("WATCH_REGION")
        or current_app.config.get("DEFAULT_REGION", "US")
    )


def page_number() -> int:
    try:
        return max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        return 1


def profile_id(create: bool = False) -> str | None:
    pid = (request.headers.get("X-Profile-Id") or request.cookies.get("wdalsir_profile") or "").strip()
    if not pid and create:
        pid = str(uuid.uuid4())
        g.profile_created = pid
    if pid:
        ensure_profile(pid, lang())
    return pid or None


def registry():
    if "registry" not in g:
        g.registry = build_registry()
    return g.registry


def error(status: int, code: str, message: str, **extra):
    payload = {"error": code, "status": status, "message": message}
    payload.update(extra)
    return jsonify(payload), status
