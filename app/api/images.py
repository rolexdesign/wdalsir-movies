"""Artwork proxy: serve TMDB and archive.org images from our own origin.

A phone on a slow line should make one connection, to us. Fetching each poster
from a second CDN it can barely reach is what made the grid look empty, so every
file is fetched once, kept on disk and returned with a long immutable cache
header. Only the whitelisted hosts and sizes are reachable through here.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
from pathlib import Path

from flask import Blueprint, Response, abort

from ..services.http import SESSION

log = logging.getLogger(__name__)

bp = Blueprint("images", __name__, url_prefix="/img")

TMDB_BASE = "https://image.tmdb.org/t/p"
ARCHIVE_BASE = "https://archive.org/services/img"

# Only the sizes the app actually asks for.
TMDB_SIZES = {"w92", "w154", "w185", "w342", "w500", "w780", "w1280"}
TMDB_FILE = re.compile(r"^[A-Za-z0-9_\-]+\.(jpg|jpeg|png|webp)$")
ARCHIVE_ID = re.compile(r"^[A-Za-z0-9._\-]{1,120}$")

CACHE_DIR = Path(os.environ.get("IMAGE_CACHE_DIR", "/tmp/wdalsir-img-cache"))
MAX_BYTES = 8 * 1024 * 1024
HEADERS = {"Cache-Control": "public, max-age=31536000, immutable"}


def _cache_path(key: str) -> Path:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
    return CACHE_DIR / digest[:2] / digest


def _serve(key: str, url: str) -> Response:
    path = _cache_path(key)
    if path.is_file():
        body = path.read_bytes()
        return Response(body, mimetype=_mimetype(path, key), headers=HEADERS)

    try:
        upstream = SESSION.get(url, timeout=20)
    except Exception as exc:  # noqa: BLE001 - any network failure is a 502 here
        log.info("image proxy could not reach %s: %s", url, exc)
        abort(502)
    if upstream.status_code != 200 or not upstream.content:
        log.info("image proxy got %s for %s", upstream.status_code, url)
        abort(404 if upstream.status_code in (403, 404) else 502)

    body = upstream.content
    if len(body) > MAX_BYTES:
        abort(502)
    content_type = upstream.headers.get("Content-Type", "").split(";")[0].strip()
    if not content_type.startswith("image/"):
        abort(404)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    except OSError:  # pragma: no cover - a full or read-only disk still serves
        log.info("image proxy could not cache %s", key)

    return Response(body, mimetype=content_type, headers=HEADERS)


def _mimetype(path: Path, key: str) -> str:
    suffix = key.rsplit(".", 1)[-1].lower()
    return {
        "png": "image/png",
        "webp": "image/webp",
        "jpeg": "image/jpeg",
        "jpg": "image/jpeg",
    }.get(suffix, "image/jpeg")


@bp.get("/tmdb/<size>/<path:name>")
def tmdb_image(size: str, name: str):
    if size not in TMDB_SIZES or not TMDB_FILE.match(name):
        abort(404)
    return _serve(f"tmdb-{size}-{name}", f"{TMDB_BASE}/{size}/{name}")


@bp.get("/archive/<identifier>")
def archive_image(identifier: str):
    if not ARCHIVE_ID.match(identifier):
        abort(404)
    return _serve(f"archive-{identifier}", f"{ARCHIVE_BASE}/{identifier}")
