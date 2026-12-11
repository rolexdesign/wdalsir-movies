# WdAlsir Movies — عالم المشاهدة بين يديك

منصة اكتشاف ومشاهدة للأفلام والمسلسلات والأنمي، مستوحاة من تجربة Stremio: تجمع المحتوى العربي والأجنبي في مكان واحد، تعرض لك المصادر القانونية للمشاهدة والترجمة، وبنظام إضافات يسمح بإضافة مصادر جديدة من غير ما تتغير الواجهة.

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-e11d2e">
  <img alt="Arabic / English" src="https://img.shields.io/badge/UI-العربية%20%2F%20English-e11d2e">
</p>

> **الحد القانوني:** المنصة لا تستضيف ولا تبث أفلاماً محمية بحقوق نشر. تشغّل المحتوى داخل المنصة فقط عندما يسمح المصدر بالتضمين (مثل أفلام الملكية العامة على Internet Archive)، وفي غير ذلك تفتح المنصة الرسمية للمشاهدة.

---

## المميزات

| | |
|---|---|
| **الأقسام** | الرئيسية والاكتشاف، الأفلام، المسلسلات، الأنمي، البحث الشامل، مكتبتي (المفضلة + قائمة المشاهدة)، المصادر والإضافات، الإعدادات |
| **الواجهة** | عربية وإنجليزية بالكامل مع تبديل فوري بين RTL و LTR، تصميم سينمائي بالأسود الداكن والأحمر، متوافقة مع الهاتف والكمبيوتر والآيفون |
| **البيانات** | بوسترات، تقييمات، تصنيفات، قصة، سنة الإصدار، طاقم العمل، تريلر |
| **المشاهدة** | عرض المصادر المتاحة لكل عنوان: تشغيل داخل المنصة حيث يُسمح بالتضمين، أو رابط رسمي للمنصة |
| **الترجمة** | بحث الترجمة العربية والإنجليزية وتحميلها |
| **المكتبة** | مفضلة وقائمة مشاهدة محفوظة في قاعدة بيانات (SQLite) لكل جهاز |
| **الإضافات** | كل مصدر إضافة مستقلة، ويمكن تركيب أي إضافة ببروتوكول Stremio من رابط |
| **بدون مفاتيح** | المنصة تشتغل فوراً بكتالوج أفلام متاحة قانونياً بدون أي مفتاح API |

## التشغيل السريع

```bash
git clone https://github.com/rolexdesign/wdalsir-movies.git
cd wdalsir-movies

python3 -m venv .venv
source .venv/bin/activate        # ويندوز: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # ضيف مفاتيحك هنا (اختياري)
python run.py                    # أو: flask --app run:app run
```

افتح: <http://127.0.0.1:8000>

للتشغيل في الإنتاج:

```bash
gunicorn run:app --bind 0.0.0.0:8000
```

## المفاتيح (كلها مجانية)

| المتغير | الخدمة | من وين تجيبه | بدونه |
|---|---|---|---|
| `TMDB_API_KEY` أو `TMDB_READ_TOKEN` | TMDB | <https://www.themoviedb.org/settings/api> | المسلسلات والأنمي والكتالوج الكامل ما تشتغل. الأفلام تشتغل من كتالوج العرض التجريبي |
| `WATCHMODE_API_KEY` | Watchmode | <https://api.watchmode.com/signup> | ما تظهر منصات المشاهدة الرسمية (نتفليكس، شاهد، برايم…) |
| `OPENSUBTITLES_API_KEY` | OpenSubtitles | <https://www.opensubtitles.com/en/consumers> | ما يشتغل بحث الترجمة |
| `OPENSUBTITLES_USERNAME` + `OPENSUBTITLES_PASSWORD` | OpenSubtitles | نفس الحساب | البحث يشتغل لكن التحميل لا |
| — | Internet Archive | بدون مفتاح | شغال دائماً |

ملاحظة: Watchmode في الخطة المجانية غير تجاري ومحدود بعدد دول، ويعطي **توفر وروابط** رسمية وليس بثاً.

## بنية المشروع

```
wdalsir-movies/
├── app/
│   ├── __init__.py          مصنع التطبيق (Flask) + تقديم الواجهة
│   ├── config.py            كل الإعدادات من متغيرات البيئة
│   ├── db.py                SQLite: الملفات الشخصية، المكتبة، الإضافات، الإعدادات
│   ├── api/                 طبقة الـ API (كل قسم في ملف)
│   │   ├── catalog.py       الرئيسية والأقسام
│   │   ├── search.py        البحث الشامل
│   │   ├── titles.py        تفاصيل عنوان + المصادر + الترجمة
│   │   ├── library.py       المفضلة وقائمة المشاهدة
│   │   ├── addons.py        تركيب وإدارة الإضافات
│   │   └── meta.py          الصحة، الإعدادات، التصنيفات
│   ├── services/            عميل لكل خدمة خارجية
│   │   ├── tmdb.py          بيانات الأفلام والمسلسلات والأنمي
│   │   ├── watchmode.py     منصات المشاهدة القانونية
│   │   ├── archive.py       أفلام الملكية العامة + كتالوج العرض
│   │   ├── subtitles.py     OpenSubtitles
│   │   ├── cache.py         كاش داخلي بسيط
│   │   └── http.py          طلبات HTTP موحّدة وأخطاء مفهومة
│   ├── addons/              نظام الإضافات
│   │   ├── base.py          عقد الإضافة (catalog / meta / stream / subtitles)
│   │   ├── builtin.py       إضافات TMDB وArchive وWatchmode وOpenSubtitles
│   │   ├── stremio.py       تشغيل أي إضافة ببروتوكول Stremio من رابط
│   │   └── registry.py      الوسيط الوحيد الذي تسأله الواجهة
│   └── data/                كتالوج العرض التجريبي (أفلام ملكية عامة)
├── frontend/                واجهة بدون build خطوة: HTML + CSS + JS
│   ├── index.html
│   ├── css/app.css
│   └── js/{i18n,api,ui,app}.js
├── tests/test_api.py        اختبارات الـ API
├── docs/                    البنية والنشر
├── render.yaml              نشر بضغطة على Render
├── Dockerfile
└── run.py
```

## نظام الإضافات

كل مصدر بيانات في المنصة إضافة. الواجهة ما تعرف TMDB ولا Watchmode: تسأل السجل (registry) فقط، فتقدر تضيف مصدر جديد من غير ما تلمس الواجهة.

**الطريقة الأولى: إضافة داخلية (Python).** أنشئ صنفاً يرث `app/addons/base.py:Addon`، حدد `resources` و`types` و`id_prefixes`، ثم أضفه في `build_registry()` داخل `app/addons/registry.py`.

**الطريقة الثانية: إضافة خارجية ببروتوكول Stremio.** من صفحة «المصادر» في المنصة الصق رابط الإضافة (`https://.../manifest.json`) واضغط «إضافة مصدر». المنصة تجيب المانيفست وتخزنه في قاعدة البيانات، وتستخدم إضافة مثل باقي المصادر.

## الـ API

| المسار | الوظيفة |
|---|---|
| `GET /api/health` | حالة المنصة والخدمات |
| `GET /api/meta` | الإعدادات، حالة المفاتيح، الإضافات، اللغات والمناطق |
| `GET /api/home` | صفوف الرئيسية + هيرو |
| `GET /api/catalog/<movie\|series\|anime>?category=&genre=&page=` | كتالوج قسم |
| `GET /api/genres/<type>` | التصنيفات |
| `GET /api/search?q=&type=all` | البحث الشامل |
| `GET /api/title/<type>/<id>?lang=&region=` | تفاصيل + مصادر + ترجمة |
| `GET /api/title/<type>/<id>/sources` | مصادر المشاهدة فقط |
| `GET /api/title/<type>/<id>/subtitles?langs=ar,en` | الترجمة فقط |
| `GET /api/library?list=favourites\|watchlist` | مكتبتي |
| `POST /api/library` / `DELETE /api/library/<type>/<id>` | إضافة/إزالة |
| `GET /api/addons` · `POST /api/addons/install` · `POST /api/addons/<id>/toggle` · `DELETE /api/addons/<id>` | إدارة الإضافات |

كل ردود الأخطاء JSON موحّدة: `{"error": "...", "message": "...", "provider": "..."}`، وعند نقص مفتاح ترجع `notice` فيه اسم المتغير ورابط الحصول على المفتاح، والواجهة تعرضه للمستخدم مباشرة.

## النشر المجاني (خطوات فعلية)

**Render (الأسهل، فيه خطة مجانية):**

1. سجّل في <https://render.com> واختر **New → Web Service** واربط مستودع GitHub.
2. الإعدادات: Build `pip install -r requirements.txt` — Start `gunicorn run:app --bind 0.0.0.0:$PORT`.
3. من **Environment** ضيف `TMDB_API_KEY` و`WATCHMODE_API_KEY` (والباقي لو حبيت).
4. Deploy، وبعد دقائق تحصل على رابط HTTPS عام مثل `https://wdalsir-movies.onrender.com`.

المستودع فيه `render.yaml` جاهز، فتقدر تختار **New → Blueprint** وتخلي Render تقرأ الإعدادات تلقائياً. الخطة المجانية توقف الخدمة عند الخمول وتعيد تشغيلها عند أول طلب (تبدأ في 30-60 ثانية).

**بدائل مجانية:** Railway (خطة تجريبية)، Fly.io، Koyeb، أو Hugging Face Spaces (Docker). أي منصة تشغّل حاوية أو أمر `gunicorn` تكفي، والمستودع فيه `Dockerfile` جاهز.

**ملاحظات مهمة للنشر:** استخدم `SECRET_KEY` طويلاً في الإنتاج، وقاعدة البيانات SQLite تكتب داخل حاوية مؤقتة على معظم الخطط المجانية، فالمكتبة تنمسح عند إعادة النشر. للحفظ الدائم اربط قرصاً (Render Disk) أو انتقل إلى Postgres لاحقاً — التغيير محصور في `app/db.py`.

## الاختبارات

```bash
python -m unittest discover -s tests -v
```

الاختبارات تشتغل بدون أي مفتاح API وبدون شبكة (تستخدم كتالوج العرض التجريبي).

## التطوير

- **إضافة قسم جديد:** أضف المسار في `frontend/js/app.js` (ROUTE_FOR_TYPE) و`CATEGORY_MAP`، وواجهة الـ API في `app/api/catalog.py`.
- **إضافة لغة:** أضف قاموسها في `frontend/js/i18n.js` وأضف الرمز إلى `LANGUAGES` في `app/api/helpers.py`.
- **تغيير التصميم:** كل الألوان متغيرات CSS في أعلى `frontend/css/app.css`.

## الترخيص

MIT — راجع [LICENSE](LICENSE). استخدامك للمحتوى مسؤوليتك: المنصة دليل ومشغّل لما يُسمح قانونياً فقط.

---

# WdAlsir Movies — English

A discovery and watch platform for films, series and anime, inspired by Stremio. It brings Arabic and international content together, shows where each title can be watched legally plus its subtitles, and uses an add-on system so new sources can be added without changing the interface.

> **Legal boundary:** the platform does not host or stream copyright-protected films. It plays content inside the app only where the source permits embedding (for example public-domain films on the Internet Archive) and otherwise links to the official service.

## Features

- **Sections:** home and discovery, movies, series, anime, global search, my library (favourites + watchlist), sources and add-ons, settings.
- **Bilingual UI:** full Arabic and English with instant RTL/LTR switching; cinematic dark-black and cinema-red theme; responsive on phones, desktop and iPhone.
- **Metadata:** posters, ratings, genres, synopsis, release year, cast and trailers.
- **Watch sources:** every title lists its legal sources, with in-app playback where embedding is allowed and official links otherwise.
- **Subtitles:** Arabic and English subtitle search and download.
- **Library:** favourites and watchlist stored in SQLite per device.
- **Add-ons:** every source is an independent add-on; any Stremio-protocol add-on can be installed by URL.
- **Runs with no keys:** a curated public-domain catalogue makes the platform usable immediately.

## Quick start

```bash
git clone https://github.com/rolexdesign/wdalsir-movies.git
cd wdalsir-movies
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # optional: add your API keys
python run.py             # http://127.0.0.1:8000
```

Production: `gunicorn run:app --bind 0.0.0.0:8000`.

## API keys (all free)

| Variable | Service | Get it from | Without it |
|---|---|---|---|
| `TMDB_API_KEY` / `TMDB_READ_TOKEN` | TMDB | https://www.themoviedb.org/settings/api | series, anime and the full catalogue are unavailable; the demo film catalogue still works |
| `WATCHMODE_API_KEY` | Watchmode | https://api.watchmode.com/signup | no official streaming services listed |
| `OPENSUBTITLES_API_KEY` | OpenSubtitles | https://www.opensubtitles.com/en/consumers | subtitle search disabled |
| `OPENSUBTITLES_USERNAME` + `OPENSUBTITLES_PASSWORD` | OpenSubtitles | same account | search works, downloads do not |
| — | Internet Archive | no key needed | always available |

Watchmode's free tier is non-commercial, limited to a few countries, and returns availability and official links rather than streams.

## How it is built

- **Backend:** Flask app factory, one blueprint per API area, one client module per external service, a TTL cache, and uniform JSON errors that carry the missing env var and the link to get the key.
- **Add-ons:** `app/addons/base.py` defines the contract (`catalog`, `meta`, `stream`, `subtitles`); `builtin.py` wires TMDB, Internet Archive, Watchmode and OpenSubtitles; `stremio.py` runs any external Stremio add-on; `registry.py` is the only thing the API talks to.
- **Frontend:** plain HTML/CSS/JS, no build step, hash router, full AR/EN dictionary, skeletons, toasts, and a responsive layout with a mobile tab bar.
- **Storage:** SQLite for profiles, library, installed add-ons and settings.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Deploy for free

Render: **New → Web Service**, build `pip install -r requirements.txt`, start `gunicorn run:app --bind 0.0.0.0:$PORT`, add the API keys under Environment. `render.yaml` is included, so **New → Blueprint** configures it automatically. Free instances sleep when idle and take 30-60 seconds to wake.

Alternatives: Railway, Fly.io, Koyeb, or Hugging Face Spaces (Dockerfile included). On most free plans the filesystem is ephemeral, so attach a Render Disk or move to Postgres (only `app/db.py` changes) if you want the library to survive redeploys.

## License

MIT — see [LICENSE](LICENSE). You are responsible for how you use the content; the platform is a guide and player for what is legally available.
