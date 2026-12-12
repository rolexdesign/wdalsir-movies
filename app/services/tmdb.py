"""TMDB client: catalogue, search, full metadata, trailers and artwork."""

from __future__ import annotations

import logging

from .cache import TTLCache
from .http import ProviderError, request_json

log = logging.getLogger(__name__)

API = "https://api.themoviedb.org/3"
# Artwork is served from our own /img route so a phone makes one connection, to us.
IMAGE_BASE = "/img/tmdb"

LANGUAGE_MAP = {"ar": "ar-SA", "en": "en-US"}
MEDIA_MAP = {"movie": "movie", "series": "tv", "anime": "tv"}

CATEGORY_PATHS = {
    ("movie", "trending"): ("/trending/movie/week", {}),
    ("movie", "popular"): ("/movie/popular", {}),
    ("movie", "top_rated"): ("/movie/top_rated", {}),
    ("movie", "upcoming"): ("/movie/upcoming", {}),
    ("movie", "now_playing"): ("/movie/now_playing", {}),
    ("series", "trending"): ("/trending/tv/week", {}),
    ("series", "popular"): ("/tv/popular", {}),
    ("series", "top_rated"): ("/tv/top_rated", {}),
    ("series", "on_the_air"): ("/tv/on_the_air", {}),
    ("anime", "trending"): (
        "/discover/tv",
        {"with_genres": "16", "with_original_language": "ja", "sort_by": "popularity.desc"},
    ),
    ("anime", "popular"): (
        "/discover/tv",
        {"with_genres": "16", "with_original_language": "ja", "sort_by": "popularity.desc", "vote_count.gte": "100"},
    ),
    ("anime", "top_rated"): (
        "/discover/tv",
        {
            "with_genres": "16",
            "with_original_language": "ja",
            "sort_by": "vote_average.desc",
            "vote_count.gte": "250",
        },
    ),
}

def image_url(path: str | None, size: str = "w500") -> str | None:
    if not path:
        return None
    if path.startswith("http"):
        return path
    return f"{IMAGE_BASE}/{size}{path}"


def year_of(payload: dict) -> int | None:
    raw = payload.get("release_date") or payload.get("first_air_date") or ""
    try:
        return int(str(raw)[:4])
    except (TypeError, ValueError):
        return None


class TMDBClient:
    provider = "tmdb"

    def __init__(self, api_key: str = "", read_token: str = "", timeout: float = 12, cache_ttl: int = 600):
        self.api_key = api_key
        self.read_token = read_token
        self.timeout = timeout
        self.cache = TTLCache(ttl=cache_ttl)
        self._genre_cache: dict[str, list[dict]] = {}

    @property
    def configured(self) -> bool:
        return bool(self.api_key or self.read_token)

    # --- transport -----------------------------------------------------
    def _headers(self) -> dict:
        headers = {"Accept": "application/json"}
        if self.read_token:
            headers["Authorization"] = f"Bearer {self.read_token}"
        return headers

    def get(self, path: str, **params) -> dict:
        if not self.configured:
            raise ProviderError(
                self.provider,
                "TMDB is not configured. Set TMDB_API_KEY or TMDB_READ_TOKEN.",
                status=503,
                code="provider_not_configured",
            )
        params = {k: v for k, v in params.items() if v not in (None, "", [])}
        if self.api_key and not self.read_token:
            params["api_key"] = self.api_key
        key = f"tmdb:{path}:{sorted(params.items())}"
        return self.cache.get_or_set(
            key, lambda: request_json("GET", API + path, self.provider, timeout=self.timeout,
                                      params=params, headers=self._headers())
        )

    # --- helpers -------------------------------------------------------
    def language(self, lang: str | None) -> str:
        return LANGUAGE_MAP.get((lang or "ar").lower(), "en-US")

    def genres(self, media_type: str, lang: str | None = None) -> list[dict]:
        tmdb_type = MEDIA_MAP.get(media_type, "movie")
        cache_key = f"{tmdb_type}:{self.language(lang)}"
        if cache_key in self._genre_cache:
            return self._genre_cache[cache_key]
        payload = self.get(f"/genre/{tmdb_type}/list", language=self.language(lang))
        genres = payload.get("genres", [])
        self._genre_cache[cache_key] = genres
        return genres

    def _genre_names(self, media_type: str, ids: list[int], lang: str | None) -> list[str]:
        try:
            lookup = {g["id"]: g["name"] for g in self.genres(media_type, lang)}
        except ProviderError:
            return []
        return [lookup[i] for i in ids if i in lookup]

    def normalize(self, payload: dict, media_type: str, lang: str | None = None) -> dict:
        genre_ids = payload.get("genre_ids") or []
        genres = self._genre_names(media_type, genre_ids, lang)
        return {
            "id": f"tmdb:{payload.get('id')}",
            "tmdb_id": payload.get("id"),
            "type": media_type,
            "title": payload.get("title") or payload.get("name") or "",
            "original_title": payload.get("original_title") or payload.get("original_name"),
            "year": year_of(payload),
            "rating": round(float(payload.get("vote_average") or 0), 1) or None,
            "votes": payload.get("vote_count"),
            "genres": genres,
            "overview": (payload.get("overview") or "").strip(),
            "poster": image_url(payload.get("poster_path"), "w342"),
            "backdrop": image_url(payload.get("backdrop_path"), "w780"),
            "provider": self.provider,
        }

    # --- endpoints -----------------------------------------------------
    def catalog(self, media_type: str, category: str = "trending", page: int = 1,
                genre: int | None = None, lang: str | None = None,
                region: str | None = None) -> dict:
        path, extra = CATEGORY_PATHS.get((media_type, category), CATEGORY_PATHS[(media_type, "popular")])
        params = {"page": page, "language": self.language(lang), "include_adult": "false"}
        params.update(extra)
        if genre:
            params["with_genres"] = str(genre)
        if region and media_type == "movie" and category == "upcoming":
            params["region"] = region
        payload = self.get(path, **params)
        items = [self.normalize(item, media_type, lang) for item in payload.get("results", [])]
        return {
            "items": items,
            "page": payload.get("page", page),
            "total_pages": payload.get("total_pages", 1),
            "has_more": payload.get("page", page) < payload.get("total_pages", 1),
        }

    def search(self, query: str, media_type: str = "all", page: int = 1, lang: str | None = None) -> dict:
        if not query.strip():
            return {"items": [], "page": page, "has_more": False}
        params = {"query": query.strip(), "page": page, "language": self.language(lang),
                  "include_adult": "false"}
        if media_type == "all":
            payload = self.get("/search/multi", **params)
            results = [r for r in payload.get("results", []) if r.get("media_type") in ("movie", "tv")]
            items = []
            for item in results:
                mapped = "movie" if item["media_type"] == "movie" else "series"
                items.append(self.normalize(item, mapped, lang))
        else:
            tmdb_type = MEDIA_MAP.get(media_type, "movie")
            payload = self.get(f"/search/{tmdb_type}", **params)
            items = [self.normalize(item, media_type, lang) for item in payload.get("results", [])]
        return {
            "items": items,
            "page": payload.get("page", page),
            "has_more": payload.get("page", page) < payload.get("total_pages", 1),
        }

    def collection(self, collection_id: int | str, media_type: str = "movie",
                   lang: str | None = None) -> dict | None:
        """A franchise/collection with its parts in release order."""
        try:
            payload = self.get(f"/collection/{collection_id}", language=self.language(lang))
        except ProviderError as exc:
            log.warning("TMDB collection %s unavailable: %s", collection_id, exc.message)
            return None
        parts = [self.normalize(part, media_type, lang) for part in payload.get("parts", [])]
        parts.sort(key=lambda card: (card.get("year") or 9999, card.get("title") or ""))
        if not parts:
            return None
        return {
            "id": f"tmdb:collection:{collection_id}",
            "name": payload.get("name"),
            "poster": image_url(payload.get("poster_path"), "w342"),
            "items": parts,
        }

    def details(self, media_type: str, tmdb_id: str | int, lang: str | None = None) -> dict:
        tmdb_type = MEDIA_MAP.get(media_type, "movie")
        payload = self.get(
            f"/{tmdb_type}/{tmdb_id}",
            language=self.language(lang),
            append_to_response="credits,videos,images,external_ids,recommendations,similar",
        )
        card = self.normalize(payload, media_type, lang)
        card["genres"] = [g["name"] for g in payload.get("genres", [])] or card["genres"]
        card["tagline"] = (payload.get("tagline") or "").strip() or None
        card["runtime"] = payload.get("runtime") or (
            payload.get("episode_run_time") or [None]
        )[0]
        card["seasons"] = payload.get("number_of_seasons")
        card["episodes"] = payload.get("number_of_episodes")
        card["status"] = payload.get("status")
        card["homepage"] = payload.get("homepage") or None
        card["imdb_id"] = (payload.get("external_ids") or {}).get("imdb_id")
        # The title page shows one big poster and one backdrop: keep them sharp but
        # still phone-sized, never the original.
        card["poster"] = image_url(payload.get("poster_path"), "w500") or card["poster"]
        card["backdrop"] = image_url(payload.get("backdrop_path"), "w780") or card["backdrop"]

        credits = payload.get("credits") or {}
        cast = []
        for person in (credits.get("cast") or [])[:12]:
            cast.append(
                {
                    "name": person.get("name"),
                    "character": person.get("character"),
                    "photo": image_url(person.get("profile_path"), "w185"),
                }
            )
        crew = credits.get("crew") or []
        directors = [c.get("name") for c in crew if c.get("job") in ("Director", "Creator")]
        card["cast"] = cast
        card["directors"] = [d for d in dict.fromkeys(directors) if d]

        trailer = None
        for video in (payload.get("videos") or {}).get("results", []):
            if video.get("site") == "YouTube" and video.get("type") in ("Trailer", "Teaser"):
                trailer = {
                    "key": video.get("key"),
                    "name": video.get("name"),
                    "url": f"https://www.youtube.com/watch?v={video.get('key')}",
                    "embed": f"https://www.youtube.com/embed/{video.get('key')}",
                }
                if video.get("type") == "Trailer":
                    break
        card["trailer"] = trailer
        card["similar"] = [
            self.normalize(item, media_type, lang)
            for item in (payload.get("recommendations") or payload.get("similar") or {}).get("results", [])[:12]
        ]

        card["collection"] = None
        belongs = payload.get("belongs_to_collection") or {}
        if belongs.get("id"):
            group = self.collection(belongs["id"], media_type, lang)
            if group:
                group["name"] = group.get("name") or belongs.get("name")
                card["collection"] = group
        return card
