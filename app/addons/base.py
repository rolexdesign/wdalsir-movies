"""The add-on contract.

An add-on can provide any of four resources, for any of the three media types:

    catalog    lists of titles (trending, popular, search results...)
    meta       full details for one title
    stream     places the title can be watched (embed or official link)
    subtitles  subtitle files for one title

Add a new source by subclassing :class:`Addon` and registering it in
``app/addons/builtin.py``, or by installing any Stremio-protocol add-on URL at
runtime. The UI never changes: it asks the registry, not the provider.
"""

from __future__ import annotations

MEDIA_TYPES = ("movie", "series", "anime")
RESOURCES = ("catalog", "meta", "stream", "subtitles")


class Addon:
    id: str = "org.wdalsir.base"
    name: str = "Base add-on"
    version: str = "1.0.0"
    description: str = ""
    types: tuple[str, ...] = MEDIA_TYPES
    resources: tuple[str, ...] = ()
    id_prefixes: tuple[str, ...] = ()
    transport: str = "builtin"
    # Lower number = preferred when several add-ons can answer the same request.
    priority: int = 50

    def manifest(self) -> dict:
        return {
            "id": self.id,
            "version": self.version,
            "name": self.name,
            "description": self.description,
            "types": list(self.types),
            "resources": list(self.resources),
            "idPrefixes": list(self.id_prefixes),
            "transport": self.transport,
        }

    # --- capability checks --------------------------------------------
    def supports(self, resource: str, media_type: str) -> bool:
        return resource in self.resources and media_type in self.types

    def matches_id(self, item_id: str) -> bool:
        if not self.id_prefixes:
            return True
        return any(item_id.startswith(prefix) for prefix in self.id_prefixes)

    # --- resources (override what you provide) -------------------------
    def catalog(self, media_type: str, catalog_id: str, **params) -> dict:
        return {"items": [], "page": params.get("page", 1), "has_more": False}

    def meta(self, media_type: str, item_id: str, **params) -> dict | None:
        return None

    def streams(self, media_type: str, item_id: str, **params) -> list[dict]:
        return []

    def subtitles(self, media_type: str, item_id: str, **params) -> list[dict]:
        return []
