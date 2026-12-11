"""Watchmode: where a title can legally be watched, with official outbound links."""

from __future__ import annotations

import logging

from .cache import TTLCache
from .http import ProviderError, request_json

log = logging.getLogger(__name__)

API = "https://api.watchmode.com/v1"

SOURCE_TYPES = {
    "sub": {"ar": "اشتراك", "en": "Subscription"},
    "free": {"ar": "مجاني", "en": "Free"},
    "rent": {"ar": "إيجار", "en": "Rent"},
    "buy": {"ar": "شراء", "en": "Buy"},
    "tve": {"ar": "تلفزيون", "en": "TV Everywhere"},
}

# Official landing pages for the services people ask about most, used when the API
# does not return a deep link for the requested region.
SOURCE_HOMEPAGES = {
    "Netflix": "https://www.netflix.com/",
    "Prime Video": "https://www.primevideo.com/",
    "Disney Plus": "https://www.disneyplus.com/",
    "Disney+": "https://www.disneyplus.com/",
    "Hulu": "https://www.hulu.com/",
    "Max": "https://www.max.com/",
    "HBO Max": "https://www.max.com/",
    "Apple TV": "https://tv.apple.com/",
    "Apple TV+": "https://tv.apple.com/",
    "Shahid": "https://shahid.mbc.net/",
    "Starz": "https://www.starz.com/",
    "Paramount Plus": "https://www.paramountplus.com/",
    "Peacock": "https://www.peacocktv.com/",
    "YouTube": "https://www.youtube.com/",
    "Google Play": "https://play.google.com/store/movies",
    "Apple TV Store": "https://tv.apple.com/",
}


class WatchmodeClient:
    provider = "watchmode"

    def __init__(self, api_key: str = "", timeout: float = 12, cache_ttl: int = 900):
        self.api_key = api_key
        self.timeout = timeout
        self.cache = TTLCache(ttl=cache_ttl)

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def sources(self, media_type: str, tmdb_id: str | int, region: str = "US") -> list[dict]:
        if not self.configured:
            raise ProviderError(
                self.provider,
                "Watchmode is not configured. Set WATCHMODE_API_KEY.",
                status=503,
                code="provider_not_configured",
            )
        wm_type = "movie" if media_type == "movie" else "tv"
        key = f"watchmode:{wm_type}:{tmdb_id}:{region}"
        payload = self.cache.get_or_set(
            key,
            lambda: request_json(
                "GET",
                f"{API}/title/{wm_type}/{tmdb_id}/sources/",
                self.provider,
                timeout=self.timeout,
                params={"apiKey": self.api_key, "regions": region},
            ),
        )
        if not isinstance(payload, list):
            return []
        out, seen = [], set()
        for row in payload:
            name = row.get("name") or "Unknown"
            url = row.get("web_url") or SOURCE_HOMEPAGES.get(name)
            if not url:
                continue
            kind = row.get("type") or "sub"
            dedupe = (name, kind, row.get("price"))
            if dedupe in seen:
                continue
            seen.add(dedupe)
            out.append(
                {
                    "addon": "org.wdalsir.watchmode",
                    "name": name,
                    "kind": "link",
                    "source_type": kind,
                    "source_label": SOURCE_TYPES.get(kind, SOURCE_TYPES["sub"]),
                    "url": url,
                    "price": row.get("price"),
                    "quality": row.get("format"),
                    "region": row.get("region") or region,
                    "official": True,
                }
            )
        order = {"sub": 0, "free": 1, "tve": 2, "rent": 3, "buy": 4}
        out.sort(key=lambda s: (order.get(s["source_type"], 9), s["name"]))
        return out
