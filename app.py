import os, httpx
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app=FastAPI(title="WdAlsir Movies")
TMDB_KEY=os.getenv("TMDB_API_KEY","")
WATCHMODE_KEY=os.getenv("WATCHMODE_API_KEY","")
app.mount("/static",StaticFiles(directory="static"),name="static")

@app.get("/")
def home(): return FileResponse("static/index.html")

@app.get("/api/search")
async def search(q:str=Query(min_length=1), lang:str="ar"):
    if not TMDB_KEY:
        return {"results":[],"notice":"أضف TMDB_API_KEY لتفعيل البحث العالمي. الواجهة تعمل حالياً ببيانات تجريبية."}
    params={"api_key":TMDB_KEY,"query":q,"language":"ar-SA" if lang=="ar" else "en-US","include_adult":"false"}
    async with httpx.AsyncClient(timeout=15) as c:
        r=await c.get("https://api.themoviedb.org/3/search/multi",params=params); r.raise_for_status(); data=r.json()
    out=[]
    for x in data.get("results",[])[:20]:
        if x.get("media_type") not in ("movie","tv"): continue
        out.append({"id":x.get("id"),"type":x.get("media_type"),"title":x.get("title") or x.get("name"),"overview":x.get("overview",""),"poster":("https://image.tmdb.org/t/p/w500"+x["poster_path"]) if x.get("poster_path") else None,"year":(x.get("release_date") or x.get("first_air_date") or "")[:4],"rating":x.get("vote_average")})
    return {"results":out}

@app.get("/api/watch/{media_type}/{tmdb_id}")
async def watch(media_type:str,tmdb_id:int,country:str="SD"):
    if not WATCHMODE_KEY: return {"sources":[],"notice":"أضف WATCHMODE_API_KEY لعرض منصات المشاهدة حسب البلد."}
    # Watchmode search maps TMDB id to Watchmode title id.
    async with httpx.AsyncClient(timeout=15) as c:
        sr=await c.get("https://api.watchmode.com/v1/search/",params={"apiKey":WATCHMODE_KEY,"search_field":"tmdb_id","search_value":tmdb_id})
        sr.raise_for_status(); results=sr.json().get("title_results",[])
        if not results:return {"sources":[]}
        wr=await c.get(f"https://api.watchmode.com/v1/title/{results[0]['id']}/sources/",params={"apiKey":WATCHMODE_KEY,"regions":country})
        wr.raise_for_status()
    return {"sources":[{"name":s.get("name"),"type":s.get("type"),"web_url":s.get("web_url"),"format":s.get("format")} for s in wr.json() if s.get("web_url")]}

@app.get("/health")
def health(): return {"ok":True,"app":"WdAlsir Movies"}
