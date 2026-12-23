# Fullstack Job Tracker

A small, working **full-stack job-application tracker**: a REST API backend and
a browser frontend with dashboard stats, search/filter, and full CRUD — built
with **zero installs**. The backend is Python standard library only
(`http.server` + `sqlite3`); the frontend is vanilla HTML/CSS/JavaScript.

> **Portfolio project** by Moosa Masoom (Master of Information Technology,
> University of Waikato, Hamilton NZ), built to demonstrate full-stack skills
> for graduate/junior software, cloud, and IT-support roles in New Zealand.
> **All seed/demo data is fictional** — invented companies, no real
> applications or people. This project does **not** use FastAPI or React
> (see "Why stdlib?" below for the honest mapping to those skills).

## The problem

A serious job hunt quickly becomes dozens of applications across job boards,
careers pages, and referrals, each at a different stage. A spreadsheet can
hold the rows, but it can't easily answer: *How many are still live? What is
my response rate? How many interviews have I actually landed? Which
applications need a follow-up?*

This tracker keeps one record per application (company, role, location,
status, dates, salary band, source, notes), lets you search/filter the list in
seconds, and computes the dashboard numbers from the same data — so the stats
can never drift from the list.

## Features

- **CRUD** job applications through a JSON REST API and a browser UI
  (add / edit / delete, with server-side validation).
- **Pipeline statuses:** `wishlist → applied → screening → interview → offer`,
  plus `rejected` and `withdrawn`.
- **Search & filter:** free-text search (company/role/location/notes),
  company substring filter, and exact status filter — combinable.
- **Dashboard stats:** total, counts by status, submitted count, **response
  rate** (responded ÷ submitted, defined below), **interviews**, offers.
- **Auth-lite demo gate:** writes require an `X-Demo-Token` header. Clearly a
  demo, **not production authentication** (see Limitations).
- **Seeded fictional demo data** (8 invented NZ-flavoured companies) so the
  dashboard is meaningful on first run.
- **Tests:** `unittest` suite covering the DB layer, validation, search,
  stats maths, auth gate, and the HTTP API end-to-end (real server, real
  requests) — no test dependencies.

## Architecture

```
Browser (vanilla JS, fetch)
  app/static/index.html · styles.css · app.js
        |  JSON over HTTP  (X-Demo-Token header on writes)
        v
Python stdlib HTTP server  (app/server.py)
  ThreadingHTTPServer · routing · JSON in/out · static file serving
  auth-lite check · ValidationError -> HTTP 400 · missing row -> 404
        |
        v
Domain / data layer  (app/db.py)
  JobStore: CRUD · search/filter · stats() · validate()
  parameterised SQL only
        |
        v
SQLite database file  (jobs.sqlite3, created on first run)
  applications table + indexes on status/company

app/seed.py     fictional demo rows + seed_demo_data()
app/__main__.py CLI: python -m app [--seed] [--stats] [--port] [--db]
tests/          unittest: test_db.py (logic/DB) · test_api.py (HTTP)
docs/demo-output.txt   captured seed + stats run
```

The layering is deliberate: `app/db.py` knows nothing about HTTP, and
`app/server.py` knows nothing about SQL — the same separation a larger
framework app would enforce, kept visible instead of hidden by scaffolding.

## Quickstart

Requires Python 3.10+. Nothing to install.

```bash
cd fullstack-job-tracker

# 1. Seed fictional demo data and print dashboard stats (no server):
python -m app --seed --stats --db demo.sqlite3

# 2. Run the app (seeds first if the DB is empty):
python -m app --seed
# -> open http://127.0.0.1:8000

# 3. Run the tests:
python -m unittest discover -s tests -v
```

Options: `--host`, `--port` (default 8000), `--db` (default `jobs.sqlite3`).
The demo token defaults to `demo-token`; override with
`JOB_TRACKER_TOKEN=... python -m app`.

Example API calls:

```bash
curl http://127.0.0.1:8000/api/stats
curl "http://127.0.0.1:8000/api/applications?status=interview&q=cloud"
curl -X POST http://127.0.0.1:8000/api/applications \
  -H "Content-Type: application/json" -H "X-Demo-Token: demo-token" \
  -d '{"company":"Example Co (fictional)","role":"IT Support Analyst","status":"applied"}'
```

## API endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/` | — | Frontend (static `index.html`, `app.js`, `styles.css`) |
| GET | `/api/health` | — | `{"status": "ok"}` |
| GET | `/api/stats` | — | Dashboard stats (see below) |
| GET | `/api/applications` | — | List; query params `q`, `status`, `company` |
| GET | `/api/applications/{id}` | — | One application, or 404 |
| POST | `/api/applications` | `X-Demo-Token` | Create (201); validation errors → 400 |
| PUT | `/api/applications/{id}` | `X-Demo-Token` | Partial update; 404 if missing |
| DELETE | `/api/applications/{id}` | `X-Demo-Token` | Delete; 404 if missing |

Application fields: `id, company*, role*, location, status, applied_date
(YYYY-MM-DD), salary_min, salary_max, source, url, notes, contact,
interview_date, created_at, updated_at` (* required). Unknown fields,
invalid statuses/dates, negative or inverted salary bands are rejected with
HTTP 400 and a plain-language `{"error": "..."}` message.

**Stats definitions (honest maths):**
`submitted` = applications in applied/screening/interview/offer/rejected
(excludes wishlist and withdrawn). `responded` = screening/interview/offer/
rejected (the employer engaged at some point). `response_rate =
responded / submitted` (0 when nothing submitted). `interviews` =
applications at interview/offer stage or with an `interview_date` recorded.

## Demo output

[`docs/demo-output.txt`](docs/demo-output.txt) is a real captured run of
`python -m app --seed --stats` against a fresh database, followed by the test
suite result. With the 8 fictional seed rows: 6 submitted, 4 responded
(66.7% response rate), 2 interviews, 1 offer.

## Why stdlib? How this maps to FastAPI / React

My CV lists **FastAPI, React, REST APIs, SQLite, JavaScript, Python, SQL**
(from internship and university projects). This project deliberately uses
**none of the frameworks**, for three reasons:

1. **Zero-install reproducibility** — anyone with Python can clone and run it
   in seconds; no `pip install`, no `npm`, no build step, no version drift.
2. **It proves the fundamentals frameworks abstract away** — HTTP routing,
   status codes, JSON serialisation, parameterised SQL, validation, and DOM
   rendering/fetch state management are all written and tested explicitly.
3. **The mapping is direct**, so the skills transfer 1:1:

| Here (stdlib / vanilla) | FastAPI / React equivalent |
|---|---|
| `app/server.py` route dispatch in `do_GET/do_POST/...` | FastAPI `@app.get/post/put/delete` routers |
| `validate()` raising `ValidationError` → 400 | Pydantic request models → automatic 422 |
| `JobStore` class with parameterised SQL | SQLAlchemy models / repository layer |
| `is_authorized()` header check | FastAPI `Depends()` security dependency (real auth would be OAuth2/JWT) |
| `app.js` render functions + `fetch` + form state | React components + `useState`/`useEffect` + fetch/axios |
| `unittest` + real HTTP calls in `test_api.py` | `pytest` + FastAPI `TestClient` |

To be explicit: **this repo does not claim FastAPI or React usage.** It
demonstrates the underlying REST/full-stack concepts those tools build on;
framework projects are on my CV/GitHub separately.

## Skills demonstrated

- Python (stdlib `http.server`, `sqlite3`, `json`, `argparse`, threading + lock
  around a shared DB connection), SQL schema/indexes/parameterised queries.
- REST API design: resources, verbs, status codes (200/201/400/401/404),
  query-param filtering, JSON error shape.
- Frontend: semantic HTML, responsive CSS, vanilla JS `fetch`, DOM rendering
  with XSS-safe escaping, form handling, client-side filter state.
- Validation & data integrity (server-side, defence in depth with DB CHECK).
- Automated testing with `unittest` (DB/logic + end-to-end HTTP), seed/demo
  data design, technical writing and honest scoping.

## Honest limitations

- **Auth-lite is not authentication.** One shared demo token, no users,
  passwords, hashing, sessions, JWT, or TLS. Never expose this server to the
  internet as-is; production would need real auth, HTTPS, and per-user data.
- **Single-user, single-file SQLite.** Fine for a personal tracker/demo; not
  built for concurrent multi-user load, and there are no migrations.
- **No pagination** (list returns everything), no sorting options beyond
  newest-applied-first, no file uploads (CV/cover-letter attachments), no
  email/calendar reminders or follow-up nudges.
- `http.server` is a development-grade server — no request logging config,
  rate limiting, CORS handling, or graceful production deployment story.
- Stats are simple counts/ratios over current status only; there is no
  status-history/audit trail, so "time in stage" analytics aren't possible.
- Frontend is intentionally plain (no framework, no charts) to keep the
  zero-build promise; a React version would add component reuse and routing.

## Licence

MIT — see [LICENSE](LICENSE).
