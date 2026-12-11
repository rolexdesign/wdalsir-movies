"""One title: metadata, where to watch it, and subtitles."""

from flask import Blueprint, current_app, jsonify, request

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
