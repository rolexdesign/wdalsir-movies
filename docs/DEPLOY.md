# Deploy — نشر المنصة

## 1) Render (recommended, free tier)

**Blueprint (fastest):**

1. <https://dashboard.render.com> → **New → Blueprint** → pick `rolexdesign/wdalsir-movies`.
2. Render reads `render.yaml`: build `pip install -r requirements.txt`, start
   `gunicorn run:app --bind 0.0.0.0:$PORT`.
3. Fill the `sync: false` variables (TMDB, Watchmode, OpenSubtitles) when prompted.
4. Deploy → you get `https://<name>.onrender.com`.

**Manual web service:** same build/start commands, runtime Python 3.11, health check path `/api/health`.

Free instances sleep after inactivity; the first request after sleep takes 30–60 seconds. The filesystem is
ephemeral: the SQLite library resets on redeploy unless you attach a Render Disk at `/app/data` and set
`DATABASE_PATH=/app/data/wdalsir.sqlite3`.

## 2) Docker anywhere

```bash
docker build -t wdalsir-movies .
docker run -p 8000:8000 --env-file .env wdalsir-movies
```

Works on Fly.io, Koyeb, Railway, Hugging Face Spaces (Docker SDK) and any VPS.

## 3) Hugging Face Spaces

1. Create a Space → SDK: **Docker** → blank.
2. Push this repo to the Space remote.
3. Add the keys under **Settings → Variables and secrets** (use *secrets* for the API keys).
4. The Space exposes port 7860 by default: set `PORT=7860` in the Space variables.

## Environment variables

| Variable | Required | Notes |
|---|---|---|
| `SECRET_KEY` | in production | long random string |
| `TMDB_API_KEY` / `TMDB_READ_TOKEN` | for the full catalogue | either one works |
| `WATCHMODE_API_KEY` | for official watch links | free, non-commercial tier |
| `OPENSUBTITLES_API_KEY` | for subtitles | free plan available |
| `OPENSUBTITLES_USERNAME` / `_PASSWORD` | for subtitle downloads | the same account |
| `DEFAULT_LANGUAGE` | no | `ar` (default) or `en` |
| `DEFAULT_REGION` | no | watch region, default `US` |
| `DATABASE_PATH` | no | default `data/wdalsir.sqlite3` |
| `ARCHIVE_LIVE_SEARCH` | no | `1` adds live archive.org search |
| `EXTERNAL_ADDONS` | no | `0` disables installing add-ons by URL |

## Checklist after deploy

- `GET /api/health` returns `{"status": "ok"}` and shows which providers are configured.
- The home page renders rows; a title page shows at least one source for an Internet Archive film.
- `/api/meta` lists the add-ons and their status.
