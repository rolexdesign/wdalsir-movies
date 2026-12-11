"""WdAlsir Movies — application factory."""

import logging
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
        html = html.replace(
            '<script src="js/i18n.js"></script>',
            f'<script>window.WDALSIR_DEFAULT_LANG = "{lang}";</script>\n  <script src="js/i18n.js"></script>',
        )
        return html

    @app.get("/")
    def index():
        return render_index()

    @app.get("/<path:path>")
    def static_or_spa(path: str):
        candidate = FRONTEND_DIR / path
        if candidate.is_file():
            return send_from_directory(str(FRONTEND_DIR), path)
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
