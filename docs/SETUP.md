# Setup guide

## 1. Requirements
* Python 3.11 or newer (tested on 3.12)
* Git (optional)
* A free Gemini API key (optional; without it the app uses its offline incident bank)

## 2. Install
```bash
cd phishguard-ai
python -m venv venv
# Windows (PowerShell):  venv\Scripts\Activate.ps1
# Windows (cmd):         venv\Scripts\activate.bat
# macOS / Linux:         source venv/bin/activate
pip install -r requirements.txt
```

## 3. Configure
Copy `.env.example` to `.env` and set:

1. `DJANGO_SECRET_KEY`: generate one:
   `python -c "import secrets; print(secrets.token_urlsafe(64))"`
2. For local development set `DEBUG=True` (otherwise Django serves no static files without `collectstatic`, and cookies require HTTPS settings; see section 7).
3. `GEMINI_API_KEY`: create a free key at https://aistudio.google.com/app/apikey
4. Leave the models as they are, then run `python manage.py check_llm`. It sends one tiny request to each model and prints OK or the exact error. If a model name is rejected, copy a current model ID from AI Studio into `GEMINI_MODEL` or `GEMINI_FALLBACK_MODEL`.
5. Optional: `PG_LEGIT_RATE=0.2` (already the default), `PG_POOL_AUTOFILL=1` for demos.

## 4. Create the database and load content
```bash
python manage.py migrate
python manage.py ingest_knowledge          # loads the 59 training cards (safe to repeat)
python manage.py seed_knowledge_questions  # the 10 pre/post questions (safe to repeat)
python manage.py createsuperuser           # admin account for /admin/
python manage.py runserver
```
Open http://127.0.0.1:8000

## 5. Make an instructor (optional)
```bash
python manage.py make_instructor <username>
```
They then see **Instructor** in the sidebar and can create classes. Superusers also see the **Research overview**.

## 6. Demo day
1. Run `python manage.py check_llm` that morning.
2. With `PG_POOL_AUTOFILL=1`, run `python manage.py fill_scenario_pool` about an hour before. It is paced to your `GEMINI_RPM`, so it takes several minutes. It stores incidents so they open instantly and do not use quota during the demo.
3. Create two demo users, finish an incident of each type with one of them so the radar, streak and leaderboard are populated.
4. Run on your own laptop if you can. Free hosts sleep and may wipe disks.

## 7. Deploying
Set these on the host (see `.env.example`):
```
DEBUG=False
DJANGO_SECRET_KEY=<long random value>
ALLOWED_HOSTS=your-domain.example
CSRF_TRUSTED_ORIGINS=https://your-domain.example
SITE_URL=https://your-domain.example
BEHIND_PROXY=1                 # when a platform proxy terminates HTTPS
SECURE_SSL_REDIRECT=1
SECURE_HSTS_SECONDS=31536000   # only once HTTPS works everywhere
DATABASE_URL=postgres://...    # do not use SQLite on a host with an ephemeral disk
```
Build step: `pip install -r requirements.txt && python manage.py collectstatic --noinput`
Start command: the included `Procfile` (migrates, loads cards and questions, runs gunicorn with 2 workers, 4 threads and a 90 s timeout).

Uploaded avatars are stored on local disk. On an ephemeral disk they disappear on restart; certificates are generated on demand and are not affected.

Run `python manage.py check --deploy` on the host: it should report no warnings.

## 8. Troubleshooting
| Symptom | Cause and fix |
|---|---|
| `ImproperlyConfigured: DJANGO_SECRET_KEY is not set` | Set it in `.env`, or `DEBUG=True` for local use. |
| `Missing staticfiles manifest entry` | Fixed in this version. On an older copy run `python manage.py collectstatic --noinput`, or set `DEBUG=True` in `.env` for local use. |
| Everything is the same five incidents | Gemini is not being used. Run `python manage.py check_llm`; see the log for `LLM CONFIG ERROR`. |
| `check_llm` says model rejected (404/400) | The model ID is wrong or retired. Pick a current one in AI Studio. |
| Incidents are slow or fall back to offline | Your free-tier minute or day limit was hit. Lower `GEMINI_RPM`, use the pool, or wait. |
| Login says "Too many failed attempts" | 5 wrong passwords lock that client and username for 15 minutes. |
| 403 on forms behind HTTPS proxy | Set `BEHIND_PROXY=1` and `CSRF_TRUSTED_ORIGINS=https://your-domain`. |
| Library page is empty | Run `python manage.py ingest_knowledge`. |
