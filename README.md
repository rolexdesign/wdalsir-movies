# WdAlsir Movies

Arabic/English movie discovery and legal watch-guide web app. It does not host copyrighted movies or bypass DRM.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```
Open http://127.0.0.1:8000

## API keys
- TMDB: request an API key at https://developer.themoviedb.org/docs/getting-started
- Watchmode: request a developer key at https://api.watchmode.com/requestApiKey/
Set `TMDB_API_KEY` and `WATCHMODE_API_KEY` as environment variables (or Render environment settings). Watchmode free tier is non-commercial with attribution and limited to up to 3 countries. It returns availability and official links, not video streams.
- For Sudan region coverage, set country parameter in app.py to an available region if SD is not supported by your provider plan.

## Free hosting (Render)
1. Push this folder to a GitHub repository.
2. On Render choose New > Blueprint and connect the repository.
3. Render detects `render.yaml`; add API keys under Environment.
4. Deploy and open the generated HTTPS URL. Free services may sleep when idle.

## Playback
The app shows official provider links. It does not embed subscription streams. Only embed video sources when the provider explicitly permits embedding (for example, authorized trailers or public-domain video providers).
