"""YouTube: a full film upload that can actually play on a thin connection.

A direct file from archive.org needs more bandwidth than some viewers have. YouTube
adapts its quality down instead, so for a public-domain film it is often the only
thing that starts at all. Only a verified full-length upload of the exact film is
used: the title has to carry the film's name and year, and the length has to match
the real runtime within a few minutes. No match means no source.
"""

from __future__ import annotations

import json
import logging
import re
from urllib.parse import quote_plus

from .cache import TTLCache
from .http import ProviderError, SESSION

log = logging.getLogger(__name__)

SEARCH_URL = "https://www.youtube.com/results?search_query={query}"
EMBED_URL = "https://www.youtube.com/embed/{video_id}"

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# Words that mean this upload is not the film itself.
REJECT = re.compile(
    r"\b(trailer|teaser|clip|scene|scenes|review|reaction|commentary|interview|"
    r"behind the scenes|making of|explained|analysis|essay|fan edit|parody|"
    r"spoof|compilation|highlights|soundtrack|theme|score|podcast)\b",
    re.I,
)
FULL_HINT = re.compile(r"(full movie|full film|full length|complete movie|full feature)", re.I)


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def _seconds(text: str) -> int:
    parts = [p for p in (text or "").split(":") if p.strip().isdigit()]
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    return 0


class YouTubeService:
    provider = "youtube"

    def __init__(self, timeout: float = 15, cache_ttl: int = 6 * 3600):
        self.timeout = timeout
        self.cache = TTLCache(ttl=cache_ttl, max_entries=256)

    # --- search ---------------------------------------------------------
    def candidates(self, title: str, year: int | None, runtime_minutes: int | None) -> list[dict]:
        if not title or not year or not runtime_minutes:
            return []
        key = f"yt:{_norm(title)}:{year}:{runtime_minutes}"
        try:
            return self.cache.get_or_set(
                key, lambda: self._search(title, int(year), int(runtime_minutes))
            ) or []
        except ProviderError as exc:
            log.info("youtube search failed for %r: %s", title, exc.message)
            return []

    def _search(self, title: str, year: int, runtime_minutes: int) -> list[dict]:
        query = f"{title} {year} full movie"
        url = SEARCH_URL.format(query=quote_plus(query))
        try:
            response = SESSION.get(
                url,
                timeout=self.timeout,
                headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"},
            )
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(self.provider, f"youtube unreachable: {exc}") from exc
        if response.status_code != 200:
            raise ProviderError(self.provider, f"youtube returned HTTP {response.status_code}")

        match = re.search(r"var ytInitialData = (\{.*?\});</script>", response.text, re.S)
        if not match:
            return []
        try:
            data = json.loads(match.group(1))
        except ValueError:
            return []

        found: list[dict] = []
        self._walk(data, found)

        target = _norm(title)
        want = runtime_minutes * 60
        out = []
        for row in found:
            video_title = row["title"]
            seconds = _seconds(row["length"])
            if not video_title or not seconds:
                continue
            if _norm(video_title).find(target) < 0:
                continue
            if str(year) not in video_title:
                continue
            if abs(seconds - want) > 240:  # a few minutes either way
                continue
            if REJECT.search(video_title):
                continue
            out.append(
                {
                    "video_id": row["video_id"],
                    "title": video_title,
                    "seconds": seconds,
                    "full_hint": bool(FULL_HINT.search(video_title)),
                }
            )
        # Prefer uploads that say they are the full film, then the length closest
        # to the real runtime.
        out.sort(key=lambda c: (not c["full_hint"], abs(c["seconds"] - want)))
        return out[:3]

    def _walk(self, node, out: list[dict]) -> None:
        if isinstance(node, dict):
            renderer = node.get("videoRenderer")
            if isinstance(renderer, dict):
                title = "".join(
                    part.get("text", "")
                    for part in (renderer.get("title") or {}).get("runs", [])
                )
                length = (renderer.get("lengthText") or {}).get("simpleText", "")
                video_id = renderer.get("videoId")
                if video_id:
                    out.append({"video_id": video_id, "title": title, "length": length})
            for value in node.values():
                self._walk(value, out)
        elif isinstance(node, list):
            for value in node:
                self._walk(value, out)

    # --- sources --------------------------------------------------------
    def full_film_sources(
        self, title: str | None, year: int | None, runtime_minutes: int | None
    ) -> list[dict]:
        sources = []
        found = self.candidates(title or "", year, runtime_minutes)
        # One source, with the other verified uploads as fallbacks inside the player.
        for position, candidate in enumerate(found[:1]):
            sources.append(
                {
                    "addon": "org.wdalsir.youtube",
                    "name": "YouTube",
                    "kind": "embed",
                    "url": EMBED_URL.format(video_id=candidate["video_id"]),
                    "video_id": candidate["video_id"],
                    "access": "free_ads",
                    "source_label": {"ar": "مجاني مع إعلانات", "en": "Free with ads"},
                    "paid": False,
                    "quality": "auto",
                    "official": False,
                    "label": {
                        "ar": "يعمل على الاتصال البطيء",
                        "en": "Works on a slow connection",
                    },
                    "legal_note": "public_domain",
                    "upload": candidate["title"][:120],
                    # The player falls through these when an upload refuses to embed.
                    "alt_video_ids": [
                        other["video_id"] for other in found[position + 1:]
                    ],
                }
            )
        return sources
