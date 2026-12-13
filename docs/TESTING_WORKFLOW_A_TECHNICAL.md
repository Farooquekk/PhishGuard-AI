# Testing workflow A: technical verification

Run top to bottom. Every line has a command and the result you should see. Use a clean virtual environment.

## A1. Automated checks
| # | Command | Expected |
|---|---|---|
| 1 | `python manage.py check` | `System check identified no issues` |
| 2 | `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| 3 | `python manage.py test tests` | `Ran 151 tests ... OK` (about 6 seconds) |
| 4 | `DEBUG=False DJANGO_SECRET_KEY=<long random> SECURE_SSL_REDIRECT=1 SECURE_HSTS_SECONDS=3600 SECURE_HSTS_PRELOAD=1 BEHIND_PROXY=1 ALLOWED_HOSTS=example.com python manage.py check --deploy` | `no issues` |
| 5 | `python manage.py ingest_knowledge` twice | `59 total (59 new...)` then `(0 new, 59 refreshed)` |
| 6 | `python manage.py seed_knowledge_questions` | 10 questions, no duplicates when repeated |
| 7 | `python manage.py check_llm` (with a real key) | `OK  gemini-3.1-flash-lite (... ms)` and the same for the fallback model. Without a key: a clear message, exit code 2 |

## A2. Configuration safety
| Check | How | Expected |
|---|---|---|
| No secret key | Remove `DJANGO_SECRET_KEY`, `DEBUG` unset, run `python manage.py check` | Refuses to start, names `DJANGO_SECRET_KEY` |
| Debug off by default | Start with only a secret key | Visiting a bad URL shows the styled 404, no stack trace |
| Health | `GET /healthz/` | `{"status": "ok"}` |
| Headers | `curl -I /accounts/login/` | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff` |

## A3. Scoring rules (these are also automated; here is the manual proof)
Log in, open any email incident, then:

| Action | Expected score |
|---|---|
| Pick Phishing, tick the real flags, write a specific reason for each, confidence "Certain" | 95 to 100 |
| Pick Phishing and tick **every** box with no reasons | Below 70, "False alarm" rows on the review page |
| Pick Phishing, tick nothing | Under 30 |
| Pick Legitimate on a phishing email | Wrong call banner, near 0 |
| Pick Phishing on a genuine email (set `PG_LEGIT_RATE=1` to force) | Exactly 0 |
| Submit twice quickly (double click) | One result, no error |

## A4. Gemini integration (needs a real key)
| Check | Expected |
|---|---|
| Set `PG_POOL_AUTOFILL=0`, start an incident | Takes a few seconds, overlay "Preparing your incident" appears. Admin > Scenarios shows `generation_source = gemini` and the model name |
| Break the primary model name (`GEMINI_MODEL=nope`) and start an incident | Still works. Log shows `LLM CONFIG ERROR`. Scenario `model_name` is the fallback model |
| Break both names | Incident still opens from the offline bank. `generation_source = demo` |
| Remove the key | App works fully offline, `check_llm` explains why |
| Burst: click Start 10 times fast | Only one incident created (4 s cooldown) |
| Logs | The API key never appears anywhere in the log output |

## A5. Data and privacy
| Check | Expected |
|---|---|
| Sign up with research box **unticked** | Dashboard opens immediately, no pre-test |
| Sign up with research box **ticked** | Redirected to the baseline check first |
| Settings > untick research | Account no longer appears in any export |
| `/instructor/` as a student | 404 |
| Export CSV | Column `participant` is a 12-character code; no username or name anywhere in the file |
| Leaderboard | Shows usernames only; hide yourself in Settings and you disappear |
| Settings > Delete my account (right password) | Account, results and certificate are gone |

## A6. Production-mode smoke test
```bash
DEBUG=False python manage.py collectstatic --noinput
gunicorn config.wsgi --workers 2 --threads 4 --timeout 90
```
`/`, `/accounts/login/`, `/knowledge/`, `/static/css/main.css`, `/static/fonts/sora-latin-700-normal.woff2` all return 200.

## A7. Security spot checks
| Check | Expected |
|---|---|
| 5 wrong passwords for one username | 6th attempt shows "Too many failed attempts" (HTTP 429), even with the right password |
| `GET /start/EMAIL/` in the address bar | Redirects to the dashboard, no incident created |
| Open another user's `/attempt/<id>/` | 404 |
| `/accounts/check-username/` 45 times in a minute | Rate limited (429) |
| Upload an avatar over 1 MB | Rejected with a message |
| Certificate download as a visitor | Redirect to login |
