"""HTTP API. One blueprint per concern; every provider sits behind the add-on registry."""

from . import addons, catalog, images, library, meta, search, titles


def register_blueprints(app) -> None:
    for module in (meta, catalog, search, titles, library, addons, images):
        app.register_blueprint(module.bp)
