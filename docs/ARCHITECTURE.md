# Architecture — WdAlsir Movies

## الشكل العام / Overview

```
browser ── HTML/CSS/JS (frontend/) ──► Flask API (app/api/) ──► Add-on registry (app/addons/registry.py)
                                                                        │
                          ┌──────────────┬──────────────┬───────────────┴──────────┐
                       TMDB          Watchmode      Internet Archive        OpenSubtitles / Stremio add-ons
                    (services/)     (services/)      (services/)               (services/, addons/)
```

The frontend knows nothing about providers. It asks the API for a catalogue, a title, its sources and its
subtitles; the API asks the registry; the registry asks every enabled add-on that declares the resource and
the media type, and returns the first good answer (catalogues, metadata) or the merged list (streams,
subtitles).

## Add-on contract

`app/addons/base.py`

| Field / method | Meaning |
|---|---|
| `id`, `name`, `version`, `description` | manifest identity |
| `types` | which of `movie`, `series`, `anime` it serves |
| `resources` | any of `catalog`, `meta`, `stream`, `subtitles` |
| `id_prefixes` | which item ids it owns (`tmdb:`, `archive:`) |
| `priority` | lower wins when several add-ons can answer |
| `catalog(media_type, catalog_id, **params)` | `{"items": [...], "page": n, "has_more": bool}` |
| `meta(media_type, item_id, **params)` | one title's full metadata |
| `streams(media_type, item_id, **params)` | `[{name, kind: embed\|link, url, ...}]` |
| `subtitles(media_type, item_id, **params)` | `[{language, download_url, ...}]` |

Built-in add-ons live in `builtin.py`. External ones use `stremio.py`, which speaks the Stremio protocol
(`/manifest.json`, `/catalog/{type}/{id}.json`, `/meta/...`, `/stream/...`, `/subtitles/...`) and is stored in
the `addons` table when installed by URL.

## Media type mapping

| UI section | internal type | TMDB path |
|---|---|---|
| الأفلام | `movie` | `/movie/...`, `/discover/movie` |
| المسلسلات | `series` | `/tv/...`, `/discover/tv` |
| الأنمي | `anime` | `/discover/tv?with_genres=16&with_original_language=ja` |

## Item ids

Ids are namespaced by add-on so any add-on can own a title: `tmdb:603`, `archive:his_girl_friday`. The
registry routes a metadata request to the add-on whose `id_prefixes` match.

## Data and state

SQLite (`app/db.py`), created on first run at `DATABASE_PATH`:

- `profiles` — one row per browser profile (id kept in `localStorage`, sent as `X-Profile-Id`, cookie fallback)
- `library` — favourites and watchlist entries with a JSON snapshot of the card
- `addons` — installed external add-ons (url + manifest + enabled flag)
- `settings` — per-profile preferences

Accounts are not implemented yet. When they are, `profiles` gains credentials and the library queries stay
the same; moving to Postgres touches only `db.py`.

## Failure behaviour

Every provider call can raise `ProviderError` (`app/services/http.py`) with a code: `provider_not_configured`,
`provider_auth`, `rate_limited`, `not_found`, `provider_error`. The registry logs and skips a failing add-on,
so one dead provider never breaks a page. When a provider is missing, the API returns a `notice` with the env
var name and the signup URL, and the UI renders it as a banner with a link.

## Caching

`app/services/cache.py` is a small in-process TTL cache keyed by provider + request. It is enough for a single
instance; for multiple workers use Redis and swap the two methods.

## Legal model

- Internet Archive titles: embedded with archive.org's own player, because the items are public domain.
- Streaming services: never proxied or embedded. Watchmode supplies the official URL and the user is sent
  there.
- The platform stores no video files and has no scraping of protected sources.
