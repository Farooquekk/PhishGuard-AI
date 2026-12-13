# What was built, fixed and added

## Groq removed, Gemini is the only LLM
* `ai_engine/llm_client.py` talks only to Gemini. Primary model `GEMINI_MODEL`, backup `GEMINI_FALLBACK_MODEL` (separate quota bucket).
* API key sent in the `x-goog-api-key` header, never in a URL; network errors are rewritten so the key cannot reach logs.
* A rejected model name raises `ModelConfigError`, logs at ERROR level and moves to the backup model. `python manage.py check_llm` tests both models.
* Circuit breaker after repeated failures; limiter counts per minute and per day and never sleeps long inside a web request.

## Audit findings and how each was handled
| ID | Finding | Status |
|---|---|---|
| C1 | Retired Groq model, AI never worked | Groq removed; Gemini client, `check_llm`, loud failure |
| C2 | Tick-all scored 100% | False alarms subtract; reasoning, verdict and calibration are separate parts. Tested |
| C3 | Unvalidated model output could crash or inflate scores | `validator.py` for scenarios; all grading numbers computed in code; model ratings clamped |
| C4 | DEBUG defaulted on, hard-coded secret | DEBUG off by default; app refuses to start without a secret key |
| C5 | Blocking LLM calls on a single sync worker | Gunicorn 2 workers x 4 threads, 90 s timeout; short limiter wait; pool for instant incidents; start overlay in the UI |
| C6 | SQLite and ephemeral disk, media not served | `DATABASE_URL` support (Postgres), media served, certificates rendered on demand. Hosts with ephemeral disks still need Postgres |
| H1 | Certificate for a 0% player | Needs all five types and average of best scores of at least 70 (`PG_PASS_MARK`); research users also need the final check |
| H2 | Urdu names rendered as boxes, long names overflowed | Embedded Unicode font, Arabic-script shaping, shrink-to-fit, tested |
| H3 | No certificate verification | Public `/certificate/verify/<code>/` and QR in the PDF |
| H4 | One perfect type beat five solid types | Skill board averages all five types (untried = 0), plus an XP board |
| H5 | Public real names | Usernames only, login required, opt-out in Settings |
| H6 | Evidence invisible | Original headers, link reveal, phone QR decode, profile card |
| H7 | One static incident for four types | 24 offline incidents including genuine ones; no repeats until exhausted |
| H8 | No tests | 151 tests, CI workflow |
| H9 | No consent or anonymisation | Consent at signup, opt-in research, pseudonymous exports, leave-study and delete-account, privacy page |
| H10 | Provenance contaminated | Every incident stores source, model, prompt version, latency; every grade stores `graded_by` |
| H11 | Prompt injection | Persona from an allow-list; user text sent as data and length capped; outputs validated |
| H12 | GET started incidents, no throttle | POST only, per-user cooldown and daily cap |
| H13 | Missing HTTPS settings | Cookie, HSTS, SSL redirect, proxy header, trusted origins (env driven) |
| H14 | No brute-force protection | 5 failures lock a client and username for 15 minutes; username check rate-limited |
| M1 | Double-submit race | Row lock plus catching the unique error |
| M2 | Survey accepted garbage | Form validation (1 to 5, valid choices), saved atomically |
| M5 | N+1 leaderboard | Aggregated queries |
| M6 | Quiz answers never a or d | Correct options balanced across a to d; option order shuffled per user |
| M7 | Confidence asked after training | Captured at the baseline |
| M9 | No statistics | Paired t-test, p-value, Cohen's d, Cronbach's alpha |
| M10 to M12 | Unpinned deps, unused DRF, no logging | Ranged pins, DRF removed, logging and `/healthz/` |
| L1 | Heavy music | Nothing loads until pressed; tracks play in full (confirm licences) |
| L2 | No error pages | Styled 404 and 500 |
| L5 | Quiz explanations unused | Shown on the learning-result page |

## Part guides: what was missing and is now done
* Part 1: full Ember UI, dashboard, radar, local fonts, sidebar HUD, login boot sequence, light theme.
* Part 2: `knowledge` app, 59 cards, BM25 retriever, ingest command, difficulty, validation with retry, scenario pool and `fill_scenario_pool`, Learn more, Analyst.
* Part 3: verdict step, five mock apps, XP, six ranks, daily mission, verdict banner, "Where it was", genuine messages (`PG_LEGIT_RATE`).
* Part 4: instructor classes, research overview, CSV exports, certificate verification, hardening, CI, demo-day steps.
* Extra: guest "try one incident" mode, landing page, calibration (confidence), scoring guide, privacy page.

## Honest limits
* **Not tested against the live Gemini API** (the build environment has no access to it). The client is covered by tests with mocked responses. Run `python manage.py check_llm` first; if a model name is wrong, change it in `.env`.
* The 59 cards were written from public CISA, FTC, NCSC and FBI guidance and are flagged `reviewed = False` in the admin. Have a team member check each card and its link before publishing a paper.
* Vector search (the optional extra in the Part 2 guide) was not added; retrieval is BM25 keyword search only.
* Free Gemini limits change. `GEMINI_RPM` and `GEMINI_DAILY_CAP` default to cautious values; set them from your AI Studio quota page.
* UI was verified by rendering pages to images and checking layout; it was not opened in a real browser here, so check the interactive behaviours (hover reveals, theme toggle, sounds) once in Chrome or Firefox using testing workflow B.
* The four music tracks are about 24 MB and their licences are unknown; remove `static/audio/*.mp3` if you cannot confirm you may use them.
