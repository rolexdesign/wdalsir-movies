"""Internet Archive: films that may legally be played inside the platform.

The bundled catalogue in ``app/data/sample_catalogue.json`` is a curated set of
public-domain films, so the platform is usable with no API key and no network.
Set ARCHIVE_LIVE_SEARCH=1 to also query archive.org for extra titles.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from urllib.parse import quote

from .cache import TTLCache
from .http import ProviderError, request_json

log = logging.getLogger(__name__)

SEARCH_API = "https://archive.org/advancedsearch.php"
METADATA_API = "https://archive.org/metadata"
EMBED_URL = "https://archive.org/embed/{identifier}"
DETAILS_URL = "https://archive.org/details/{identifier}"
THUMB_URL = "/img/archive/{identifier}"

CATEGORY_SORTS = {
    "trending": "downloads",
    "popular": "popular",
    "top_rated": "rating",
    "recent": "year",
}


class ArchiveService:
    provider = "archive"

    def __init__(self, data_path: str | Path, live_search: bool = False,
                 timeout: float = 12, cache_ttl: int = 900):
        self.data_path = Path(data_path)
        self.live_search_enabled = live_search
        self.timeout = timeout
        self.cache = TTLCache(ttl=cache_ttl)
        self._items: list[dict] | None = None

    # --- bundled catalogue ---------------------------------------------
    def items(self) -> list[dict]:
        if self._items is not None:
            return self._items
        if not self.data_path.exists():
            log.warning("sample catalogue missing at %s", self.data_path)
            self._items = []
            return self._items
        payload = json.loads(self.data_path.read_text(encoding="utf-8"))
        self._items = payload.get("items", [])
        return self._items

    @staticmethod
    def identifier(item_id: str) -> str:
        return item_id.split(":", 1)[1] if ":" in item_id else item_id

    def card(self, item: dict) -> dict:
        ident = item["archive_id"]
        return {
            "id": item["id"],
            "type": item.get("type", "movie"),
            "title": item.get("title"),
            "year": item.get("year"),
            "rating": item.get("rating"),
            "genres": item.get("genres", []),
            "overview": item.get("overview", ""),
            "poster": item.get("poster") or THUMB_URL.format(identifier=ident),
            "backdrop": item.get("backdrop") or THUMB_URL.format(identifier=ident),
            "provider": self.provider,
            "legal_note": "public_domain",
        }

    # --- catalogue -----------------------------------------------------
    def catalog(self, category: str = "trending", page: int = 1, per_page: int = 24,
                genre: str | None = None, query: str | None = None) -> dict:
        items = list(self.items())
        if query:
            needle = query.strip().lower()
            items = [
                i for i in items
                if needle in (i.get("title") or "").lower()
                or needle in (i.get("overview") or "").lower()
                or any(needle in g.lower() for g in i.get("genres", []))
            ]
        if genre:
            items = [i for i in items if genre.lower() in [g.lower() for g in i.get("genres", [])]]

        field = CATEGORY_SORTS.get(category, "downloads")
        if field == "rating":
            items.sort(key=lambda i: (i.get("rating") or 0, i.get("downloads") or 0), reverse=True)
        elif field == "popular":
            items.sort(key=lambda i: ((i.get("rating") or 0) * 10 + min(i.get("downloads") or 0, 500000) / 500000), reverse=True)
        elif field == "year":
            items.sort(key=lambda i: (i.get("year") or 0, i.get("rating") or 0), reverse=True)
        else:
            items.sort(key=lambda i: i.get("downloads") or 0, reverse=True)

        total = len(items)
        start = max(0, (page - 1) * per_page)
        chunk = items[start:start + per_page]
        return {
            "items": [self.card(i) for i in chunk],
            "page": page,
            "total": total,
            "has_more": start + per_page < total,
        }

    def genres(self) -> list[str]:
        seen: list[str] = []
        for item in self.items():
            for genre in item.get("genres", []):
                if genre not in seen:
                    seen.append(genre)
        return sorted(seen)

    # --- metadata ------------------------------------------------------
    def find(self, item_id: str) -> dict | None:
        for item in self.items():
            if item["id"] == item_id or item["archive_id"] == item_id:
                return item
        return None

    def meta(self, item_id: str) -> dict | None:
        item = self.find(item_id)
        if not item:
            return None
        card = self.card(item)
        card.update(
            {
                "tagline": None,
                "runtime": item.get("runtime"),
                "creator": item.get("creator"),
                "cast": [],
                "directors": [item["creator"]] if item.get("creator") else [],
                "trailer": None,
                "similar": [
                    self.card(other)
                    for other in self.items()
                    if other["id"] != item["id"]
                    and set(other.get("genres", [])) & set(item.get("genres", []))
                ][:12],
                "details_url": DETAILS_URL.format(identifier=item["archive_id"]),
            }
        )
        enriched = self.enrich(item["archive_id"])
        if enriched.get("runtime"):
            card["runtime"] = enriched["runtime"]
        if enriched.get("description") and len(enriched["description"]) > len(card["overview"]):
            card["overview"] = enriched["description"]
        return card

    def enrich(self, identifier: str) -> dict:
        """Best-effort extra metadata from archive.org (never fatal)."""
        try:
            return self.cache.get_or_set(
                f"archive:meta:{identifier}", lambda: self._fetch_metadata(identifier)
            )
        except ProviderError:
            return {}

    def _fetch_metadata(self, identifier: str) -> dict:
        payload = request_json("GET", f"{METADATA_API}/{identifier}", self.provider, timeout=self.timeout)
        meta = payload.get("metadata") or {}
        runtime = meta.get("runtime")
        try:
            runtime = int(str(runtime).split(":")[0]) * 60 + int(str(runtime).split(":")[1]) if ":" in str(runtime) else int(runtime)
        except (TypeError, ValueError):
            runtime = None
        description = meta.get("description")
        if isinstance(description, list):
            description = " ".join(str(d) for d in description)
        return {"runtime": runtime, "description": (description or "")[:1200]}

    # --- streams -------------------------------------------------------
    def playable_file(self, identifier: str) -> dict:
        """The best direct video file for an archive item (empty dict when none)."""
        try:
            return self.cache.get_or_set(
                f"archive:playable:{identifier}", lambda: self._resolve_playable(identifier)
            )
        except ProviderError:
            return {}

    def _resolve_playable(self, identifier: str) -> dict:
        payload = request_json("GET", f"{METADATA_API}/{identifier}", self.provider, timeout=self.timeout)
        best: tuple[int, dict] | None = None
        for entry in payload.get("files") or []:
            name = str(entry.get("name") or "")
            lower = name.lower()
            if not lower.endswith((".mp4", ".m4v", ".webm", ".ogv")):
                continue
            if "thumb" in lower or "sample" in lower or lower.endswith(".gif"):
                continue
            fmt = str(entry.get("format") or "").lower()
            try:
                size = int(entry.get("size") or 0)
            except (TypeError, ValueError):
                size = 0
            # The smallest file that is still the whole film: on a thin line every
            # megabyte of master is time spent buffering.
            score = -size
            if lower.endswith((".mp4", ".m4v")):
                score += 10 ** 12  # a browser plays these natively
            if size < 20 * 1024 * 1024:
                score -= 10 ** 14
            if best is None or score > best[0]:
                best = (score, entry)
        if not best:
            return {}
        entry = best[1]
        name = str(entry.get("name"))
        try:
            length = float((payload.get("metadata") or {}).get("length") or entry.get("length") or 0)
        except (TypeError, ValueError):
            length = 0.0
        return {
            # Direct from archive.org: the browser streams and seeks it natively.
            # /api/stream/<id>/<file> relays the same file for networks where the
            # direct route is blocked.
            "url": f"https://archive.org/download/{quote(identifier)}/{quote(name)}",
            "relay_url": f"/api/stream/{quote(identifier)}/{quote(name)}",
            "file": name,
            "size": int(entry.get("size") or 0) or None,
            "length": length or None,
            "format": entry.get("format"),
        }

    # --- a free copy of a film we are looking at ------------------------
    def match_title(self, title: str | None, year: int | None) -> dict | None:
        """This exact film on archive.org, when a public-domain copy exists."""
        if not title:
            return None
        key = f"archive:match:{title.strip().lower()}:{year or ''}"
        try:
            return self.cache.get_or_set(key, lambda: self._match_title(title, year))
        except ProviderError:
            return None

    @staticmethod
    def _norm(value: str | None) -> str:
        return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()

    def _match_title(self, title: str, year: int | None) -> dict | None:
        params = {
            "q": f'mediatype:(movies) AND title:("{title.strip()}")',
            "fl[]": ["identifier", "title", "year", "downloads"],
            # A wide net: the exact film is often ranked below trailers, commentaries
            # and re-uploads, and the exact title+year check below does the filtering.
            "rows": 40,
            "page": 1,
            "output": "json",
        }
        payload = request_json("GET", SEARCH_API, self.provider, timeout=self.timeout, params=params)
        target = self._norm(title)
        if not year:
            return None
        for doc in (payload.get("response") or {}).get("docs", []):
            raw_title = str(doc.get("title") or "")
            # The year can sit in the title ("Night of the Living Dead (1968)") or
            # in its own field. The item has to state one, and it has to be this
            # film's year: without that, a title match is a guess, and a guess
            # offers a stranger's upload as the movie.
            found_year = None
            match = re.search(r"\((\d{4})\)\s*$", raw_title)
            if match:
                found_year = int(match.group(1))
            if not found_year:
                try:
                    found_year = int(str(doc.get("year"))[:4])
                except (TypeError, ValueError):
                    found_year = None
            if not found_year or abs(int(year) - found_year) > 1:
                continue
            if self._norm(re.sub(r"\(\d{4}\)", "", raw_title)) != target:
                continue
            ident = doc.get("identifier")
            if not ident:
                continue
            playable = self.playable_file(ident)
            if not playable.get("url"):
                continue
            if not self._is_feature(playable):
                # A three-minute clip that happens to share the title is not the film.
                log.info("archive match %s for %r is too short to be the film", ident, title)
                continue
            return {
                "identifier": ident,
                "title": doc.get("title"),
                "year": found_year,
                "url": playable["url"],
                "poster": THUMB_URL.format(identifier=ident),
                "runtime_seconds": playable.get("length"),
            }
        return None

    @staticmethod
    def _is_feature(playable: dict) -> bool:
        """Long enough to be a film rather than a trailer or a clip."""
        length = playable.get("length") or 0
        size = playable.get("size") or 0
        if length:
            return 2400 <= float(length) <= 4 * 3600  # a feature, not a clip or a marathon
        return int(size) >= 120 * 1024 * 1024

    def streams(self, item_id: str) -> list[dict]:
        ident = self.identifier(item_id)
        sources: list[dict] = []
        playable = self.playable_file(ident)
        if playable.get("url"):
            sources.append(
                {
                    "addon": "org.wdalsir.archive",
                    "name": "Internet Archive",
                    "kind": "video",
                    "url": playable["url"],
                    "fallback": playable.get("relay_url") or playable["url"],
                    "mime": "video/mp4",
                    "poster": THUMB_URL.format(identifier=ident),
                    "label": {"ar": "تشغيل مباشر", "en": "Play directly"},
                    "quality": "MP4",
                    "official": True,
                    "legal_note": "public_domain",
                }
            )
        sources.append(
            {
                "addon": "org.wdalsir.archive",
                "name": "Internet Archive",
                "kind": "embed",
                "url": EMBED_URL.format(identifier=ident),
                "label": {"ar": "مشاهدة داخل المنصة", "en": "Watch in platform"},
                "quality": None,
                "official": True,
                "legal_note": "public_domain",
            }
        )
        sources.append(
            {
                "addon": "org.wdalsir.archive",
                "name": "Internet Archive",
                "kind": "link",
                "url": DETAILS_URL.format(identifier=ident),
                "label": {"ar": "صفحة الفيلم على الأرشيف", "en": "Film page on Archive"},
                "official": True,
                "legal_note": "public_domain",
            },
        )
        return sources

    # --- optional live search ------------------------------------------
    def search_live(self, query: str, rows: int = 12) -> list[dict]:
        if not self.live_search_enabled or not query.strip():
            return []
        params = {
            "q": f'title:("{query.strip()}") AND mediatype:(movies)',
            "fl[]": ["identifier", "title", "year", "description", "subject"],
            "rows": rows,
            "page": 1,
            "output": "json",
        }
        try:
            payload = request_json("GET", SEARCH_API, self.provider, timeout=self.timeout, params=params)
        except ProviderError:
            return []
        out = []
        for doc in payload.get("response", {}).get("docs", []):
            ident = doc.get("identifier")
            if not ident:
                continue
            subject = doc.get("subject") or []
            if isinstance(subject, str):
                subject = [s.strip() for s in subject.split(";")]
            try:
                year = int(str(doc.get("year"))[:4])
            except (TypeError, ValueError):
                year = None
            out.append(
                {
                    "id": f"archive:{ident}",
                    "type": "movie",
                    "title": doc.get("title") or ident,
                    "year": year,
                    "rating": None,
                    "genres": subject[:3],
                    "overview": str(doc.get("description") or "")[:400],
                    "poster": THUMB_URL.format(identifier=ident),
                    "backdrop": THUMB_URL.format(identifier=ident),
                    "provider": self.provider,
                    "legal_note": "public_domain",
                }
            )
        return out
