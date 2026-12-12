"""WdAlsir Movies — application factory."""

import logging
import re
from pathlib import Path

from flask import Flask, g, jsonify, send_from_directory
from werkzeug.exceptions import HTTPException

from .config import Config
from .db import init_db

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def create_app(config_object: type = Config) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config.from_object(config_object)
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    logging.basicConfig(level=getattr(logging, app.config.get("LOG_LEVEL", "INFO"), logging.INFO))

    init_db(app)

    from .services.factory import build_services

    app.extensions["services"] = build_services(app.config)

    from .api import register_blueprints

    register_blueprints(app)

    # --- frontend ------------------------------------------------------
    def render_index() -> str:
        """Serve the SPA shell with the configured default language baked in."""
        lang = app.config.get("DEFAULT_LANGUAGE", "ar")
        direction = "rtl" if lang == "ar" else "ltr"
        html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
        html = html.replace('<html lang="ar" dir="rtl">', f'<html lang="{lang}" dir="{direction}">')
        # The script tag carries a cache-busting version, so match it loosely.
        html = re.sub(
            r'<script src="(js/i18n\.js[^"]*)"></script>',
            lambda m: f'<script>window.WDALSIR_DEFAULT_LANG = "{lang}";</script>\n  <script src="{m.group(1)}"></script>',
            html,
            count=1,
        )
        return html

    @app.get("/")
    def index():
        return render_index()

    @app.get("/<path:path>")
    def static_or_spa(path: str):
        candidate = FRONTEND_DIR / path
        if candidate.is_file():
            # Fonts, CSS and JS rarely change and are the heaviest part of the shell,
            # so let the phone keep them. HTML always revalidates.
            # Fonts and artwork never change under the same name, so they can live
            # forever in the cache. Code keeps a short life so a deploy is not
            # invisible behind a year-old copy, and the tags carry a version too.
            immutable = path.endswith((".woff2", ".woff", ".svg", ".png", ".jpg", ".webp", ".ico"))
            max_age = 31536000 if immutable else 3600
            response = send_from_directory(str(FRONTEND_DIR), path, max_age=max_age)
            response.headers["Cache-Control"] = (
                "public, max-age=31536000, immutable" if immutable else "public, max-age=3600"
            )
            return response
        if path.startswith("api/"):
            return jsonify({"error": "not_found", "path": path}), 404
        return render_index()

    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException):
        return (
            jsonify(
                {
                    "error": exc.name.lower().replace(" ", "_"),
                    "status": exc.code,
                    "message": exc.description,
                }
            ),
            exc.code,
        )

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):  # pragma: no cover - safety net
        app.logger.exception("unhandled error: %s", exc)
        return jsonify({"error": "internal_error", "message": str(exc)}), 500

    @app.after_request
    def add_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        created = g.pop("profile_created", None)
        if created:
            response.set_cookie(
                "wdalsir_profile", created, max_age=31536000, samesite="Lax"
            )
        return response

    return app
