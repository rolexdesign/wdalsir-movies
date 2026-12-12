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

# Free services that play without any account at all. Anything else that is free
# is labelled "free with ads" rather than promising a sign-up it cannot keep.
NO_ACCOUNT = {
    "tubi", "plex", "youtube", "pluto", "crackle", "filmrise", "fawesome",
    "cineverse", "freevee", "popcornflix", "roku channel", "shout factory tv",
    "pbs", "red bull", "runtime",
}

AD_SUPPORTED = {
    "tubi", "pluto tv", "plutotv", "plex", "plex free", "youtube", "youtube free",
    "freevee", "amazon freevee", "crackle", "filmrise", "rakuten tv", "popcornflix",
    "shout! factory tv", "shout factory tv", "vudu free", "pbs", "pbs kids",
    "red bull tv", "kanopy", "hoopla", "runtime", "runtime free", "movies plus",
}

# The order a person actually wants: watch it now without an account, then the
# ones that cost something.
ACCESS_ORDER = {
    "free_no_account": 0,
    "free_ads": 1,
    "sub": 2,
    "tve": 3,
    "rent": 4,
    "buy": 5,
}

ACCESS_LABELS = {
    "free_no_account": {"ar": "مجاني بدون حساب", "en": "Free, no account"},
    "free_ads": {"ar": "مجاني مع إعلانات", "en": "Free with ads"},
    "sub": {"ar": "اشتراك مدفوع", "en": "Paid subscription"},
    "tve": {"ar": "بتلفزيونك", "en": "With your TV login"},
    "rent": {"ar": "إيجار", "en": "Rent"},
    "buy": {"ar": "شراء", "en": "Buy"},
}

PAID = {"sub", "tve", "rent", "buy"}


# Links that are not a page for this film: a live channel, a search, a shop front.
GENERIC_URL_HINTS = ("tv.youtube.com/browse/", "youtube.com/results", "/search?query=")


def is_title_link(url: str) -> bool:
    lowered = url.lower()
    if any(hint in lowered for hint in GENERIC_URL_HINTS):
        return False
    path = lowered.split("://", 1)[-1].split("/", 1)
    return len(path) > 1 and len(path[1].strip("/")) > 0


def normalize_name(name: str) -> str:
    value = (name or "").strip().lower()
    for suffix in (" tv", " free", " plus", "+", " (via amazon prime)", " (via hulu)"):
        value = value.replace(suffix, "")
    return value.strip()


def classify(name: str, source_type: str) -> str:
    """Turn a Watchmode source row into the access a person cares about."""
    if source_type == "free":
        return "free_no_account" if normalize_name(name) in NO_ACCOUNT else "free_ads"
    if source_type in ("sub", "tve", "rent", "buy"):
        return source_type
    return "sub"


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

        def fetch(where: str):
            key = f"watchmode:{wm_type}:{tmdb_id}:{where}"

            def call():
                try:
                    return request_json(
                        "GET",
                        f"{API}/title/{wm_type}-{tmdb_id}/sources/",
                        self.provider,
                        timeout=self.timeout,
                        params={"apiKey": self.api_key, "regions": where},
                    )
                except ProviderError as exc:
                    # A country Watchmode does not cover is not a failure.
                    log.info("watchmode has no listings for %s: %s", where, exc.message)
                    return []

            return self.cache.get_or_set(key, call)

        payload = fetch(region)
        if (not isinstance(payload, list) or not payload) and region.upper() != "US":
            # Nothing listed for this country: show what exists rather than nothing.
            payload = fetch("US")
            region = "US"
        if not isinstance(payload, list):
            return []
        out, seen = [], set()
        for row in payload:
            name = row.get("name") or "Unknown"
            # Only a link that lands on this title counts. A service homepage is
            # not a source: it makes people hunt for the film themselves.
            url = (row.get("web_url") or "").strip()
            if not url.startswith("http") or not is_title_link(url):
                continue
            kind = row.get("type") or "sub"
            access = classify(name, kind)
            dedupe = (name, access, row.get("price"))
            if dedupe in seen:
                continue
            seen.add(dedupe)
            out.append(
                {
                    "addon": "org.wdalsir.watchmode",
                    "name": name,
                    "kind": "link",
                    "source_type": kind,
                    "access": access,
                    "source_label": ACCESS_LABELS[access],
                    "paid": access in PAID,
                    "url": url,
                    "price": row.get("price"),
                    "quality": row.get("format"),
                    "region": row.get("region") or region,
                    "official": True,
                }
            )
        out.sort(key=lambda s: (ACCESS_ORDER.get(s["access"], 9), s["name"]))
        return out
