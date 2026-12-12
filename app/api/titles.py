"""One title: metadata, where to watch it, and subtitles."""

import requests
from flask import Blueprint, Response, current_app, jsonify, request
from urllib.parse import quote

from ..services.http import ProviderError
from .helpers import error, lang, media_type, region, registry

bp = Blueprint("titles", __name__, url_prefix="/api")


def _notice(providers: dict, name: str, ar: str, en: str) -> dict:
    info = providers.get(name, {})
    return {
        "code": "provider_not_configured",
        "provider": name,
        "env": info.get("env"),
        "url": info.get("url"),
        "message": {"ar": ar, "en": en},
    }


@bp.get("/title/<media_type_slug>/<path:item_id>")
def title(media_type_slug: str, item_id: str):
    kind = media_type(media_type_slug)
    reg = registry()
    item = reg.meta(kind, item_id, lang=lang())
    if not item:
        return error(404, "not_found", f"No metadata for {item_id}")

    sources = reg.streams(kind, item_id, region=region())

    # If this exact film has a public-domain copy, it is the best answer: it plays
    # here, now, with no account. It goes first and it says so.
    free_copy = None
    free_copy_runtime = None
    if kind == "movie" and not item_id.startswith("archive:"):
        archive = reg.get("org.wdalsir.archive")
        if archive is not None:
            match = archive.match_title(item.get("title"), item.get("year"))
            if match:
                free_copy_runtime = match.get("runtime_seconds")
                free_copy = {
                    "addon": "org.wdalsir.archive",
                    "name": "Internet Archive",
                    "kind": "video",
                    "url": match["url"],
                    "fallback": f"https://archive.org/details/{match['identifier']}",
                    "mime": "video/mp4",
                    "poster": match["poster"],
                    "access": "free_no_account",
                    "source_label": {"ar": "مجاني بدون حساب", "en": "Free, no account"},
                    "paid": False,
                    "quality": "MP4",
                    "official": True,
                    "legal_note": "public_domain",
                    "label": {
                        "ar": "ملف مباشر — يحتاج اتصال سريع",
                        "en": "Direct file — needs a fast connection",
                    },
                }
                sources = [free_copy] + [s for s in sources if s.get("kind") != "video"]

    # A public-domain film gets a YouTube upload first when one verifies: YouTube
    # lowers its quality to fit the line, which a direct file cannot do.
    is_public_domain = any(s.get("legal_note") == "public_domain" for s in sources)
    if kind == "movie" and is_public_domain:
        youtube = current_app.extensions["services"].get("youtube")
        if youtube is not None:
            runtime = item.get("runtime")
            if not runtime and free_copy:
                runtime = round((free_copy_runtime or 0) / 60) or None
            found = youtube.full_film_sources(item.get("title"), item.get("year"), runtime)
            if found:
                sources = found + [s for s in sources if s.get("kind") != "embed"]
    languages = (request.args.get("langs") or "ar,en").strip()
    subtitles = reg.subtitles(kind, item_id, languages=languages)

    providers = reg.provider_status()
    notices = []
    if not sources:
        if not providers["watchmode"]["configured"]:
            notices.append(
                _notice(
                    providers,
                    "watchmode",
                    "مصادر المشاهدة الرسمية محتاجة مفتاح Watchmode. المفتاح مجاني.",
                    "Official watch sources need a Watchmode key. The key is free.",
                )
            )
    if not subtitles and not providers["opensubtitles"]["configured"]:
        notices.append(
            _notice(
                providers,
                "opensubtitles",
                "بحث الترجمة محتاج مفتاح OpenSubtitles.",
                "Subtitle search needs an OpenSubtitles key.",
            )
        )

    return jsonify({"item": item, "sources": sources, "subtitles": subtitles, "notices": notices})


@bp.get("/title/<media_type_slug>/<path:item_id>/sources")
def title_sources(media_type_slug: str, item_id: str):
    kind = media_type(media_type_slug)
    return jsonify({"sources": registry().streams(kind, item_id, region=region())})


@bp.get("/title/<media_type_slug>/<path:item_id>/subtitles")
def title_subtitles(media_type_slug: str, item_id: str):
    kind = media_type(media_type_slug)
    languages = (request.args.get("langs") or "ar,en").strip()
    return jsonify(
        {
            "subtitles": registry().subtitles(
                kind,
                item_id,
                languages=languages,
                season=request.args.get("season", type=int),
                episode=request.args.get("episode", type=int),
            )
        }
    )


@bp.get("/subtitles/<file_id>/download")
def subtitle_download(file_id: str):
    client = current_app.extensions["services"]["subtitles"]
    try:
        url = client.download_link(file_id)
    except ProviderError as exc:
        return error(exc.status, exc.code, exc.message, provider=exc.provider)
    return jsonify({"url": url, "file_id": file_id})

ARCHIVE_STREAM_BASE = "https://archive.org/download"
STREAM_CHUNK = 256 * 1024


@bp.get("/stream/<ident>/<path:filename>")
def stream(ident: str, filename: str):
    """Relay an archive.org video file with Range support.

    Playing archive.org directly is unusable on slow mobile networks; the
    server can reach it far more reliably, so the browser streams from us.
    """
    upstream_url = f"{ARCHIVE_STREAM_BASE}/{quote(ident)}/{quote(filename)}"
    headers = {"User-Agent": "WdAlsirMovies/1.0"}
    range_header = request.headers.get("Range")
    if range_header:
        headers["Range"] = range_header
    try:
        upstream = requests.get(upstream_url, headers=headers, stream=True, timeout=45,
                                allow_redirects=True)
    except requests.RequestException:
        return error(502, "stream_unavailable", "Could not reach the video source")

    def relay():
        try:
            for chunk in upstream.iter_content(chunk_size=STREAM_CHUNK):
                if chunk:
                    yield chunk
        finally:
            upstream.close()

    response = Response(relay(), status=upstream.status_code)
    for header in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges",
                   "Last-Modified", "ETag"):
        value = upstream.headers.get(header)
        if value:
            response.headers[header] = value
    response.headers.setdefault("Accept-Ranges", "bytes")
    response.headers["Cache-Control"] = "public, max-age=3600"
    return response
