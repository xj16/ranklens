# RankLens

**Open-source SEO & content intelligence dashboard.** A free, self-hosted
alternative to a Semrush seat: crawl a site, audit on-page SEO, cluster
keywords with **local** embeddings, and draft writer-ready content briefs —
all **100% offline**, with **no API keys required**.

<p align="center">
  <em>Django + FastAPI backend · React + Vite + TypeScript frontend · local ML · zero paid services</em>
</p>

---

## Why

Keyword research, on-page auditing, and content planning tools are powerful but
expensive and cloud-locked. RankLens does the core 80% of that work on your own
machine, for free, with your data never leaving your laptop:

- **No subscription.** Everything runs locally.
- **No API keys.** Optional Semrush / Google Analytics adapters are *bring-your-own-key* and never required.
- **No lock-in.** Plain Python + a small React app you can read in an afternoon.
- **Privacy-first.** Keyword lists and crawl data stay on your box.

If you *do* have a local LLM (Ollama) or the heavy ML extras installed, RankLens
transparently uses them for higher-quality output — but it degrades gracefully
to lightweight, dependency-free implementations when they're absent.

## Features

| Feature | What it does | Offline? |
| --- | --- | --- |
| **On-page audit** | Parses a page and scores it 0–100 across title, meta, headings, content depth, images/alt, canonical, viewport, Open Graph, schema.org, `noindex`, and more — with prioritized, actionable issues. | ✅ Always |
| **Site crawl** | Breadth-first crawl of one host (`requests`), robots.txt-aware, with an optional **Selenium** headless-Chrome fallback for JS-heavy sites. | ✅ (crawl needs network) |
| **Keyword clustering** | Groups a flat keyword list into topical clusters so you know how many pages to build. Uses local **Hugging Face** sentence-transformers when available, falls back to **scikit-learn** TF-IDF, then to a pure-Python TF-IDF. | ✅ Always |
| **Content briefs** | Drafts a title, meta description, H2 outline, key terms, questions, and a competitive word-count target — exportable as Markdown. Optional local **Ollama** polish. | ✅ Always |
| **BYO-key adapters** | Optional Semrush & GA4 connectors for extra data. Inert (and free) unless you supply your own key. | n/a |
| **Dashboard** | A React + Tailwind UI with three tools. The audit / cluster / brief tabs run **entirely in the browser** (client-side mirrors of the engine), so the dashboard is useful even with no backend running. | ✅ Always |

## Architecture

```
┌────────────────────────────┐        ┌──────────────────────────────┐
│  frontend/ (React + Vite)  │        │        backend/              │
│                            │  HTTP  │                              │
│  • On-page Audit tab       │ ─────► │  api/    FastAPI service     │
│  • Keyword Clusters tab    │        │          (stateless engine   │
│  • Content Brief tab       │        │           over REST)         │
│                            │        │                              │
│  In-browser TS mirrors of  │        │  seo/    Pure-Python engine  │
│  the engine → works with   │        │          crawler / audit /   │
│  no backend at all.        │        │          clustering / briefs │
└────────────────────────────┘        │                              │
                                       │  core/   Django app          │
                                       │          models + admin +    │
                                       │          JSON API + mgmt cmds│
                                       │                              │
                                       │  PostgreSQL (or SQLite)      │
                                       └──────────────────────────────┘
```

**Two backends, one engine.** The `seo/` package is a pure, import-safe Python
library with no framework dependencies. Both **FastAPI** (low-latency, stateless
analysis for the frontend) and **Django** (persistence, admin, management
commands) call into it. This keeps the core logic testable in isolation and
reusable from either service.

## Tech stack

- **Backend:** Python 3.11+, **Django 5**, **FastAPI**, Pydantic, `requests`, **Selenium** (optional JS rendering)
- **Machine learning:** **scikit-learn** + NumPy (TF-IDF), **Hugging Face** `sentence-transformers` (optional local embeddings)
- **Database:** **PostgreSQL** in production (via `psycopg2`), SQLite for zero-config local dev
- **Frontend:** **React 18**, **Vite**, **TypeScript** (strict), **TailwindCSS**
- **Tooling:** pytest + pytest-django, Docker Compose, **GitHub Actions** CI
- **Optional LLM:** local **Ollama** for content-brief polishing (never required)

## Quick start

### 1. The dashboard alone (no backend)

The three dashboard tools each ship a client-side mirror of the engine, so you
can just run the frontend:

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
```

Paste HTML into the **Audit** tab, drop keywords into the **Clusters** tab, or
draft a brief — all in the browser, offline.

### 2. Full stack (Django + FastAPI + React)

```bash
# --- backend ---
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed_demo                # optional demo data

# FastAPI (what the frontend calls):
uvicorn api.main:app --reload --port 8000 # http://localhost:8000/docs

# Django admin + persistence (separate terminal):
python manage.py runserver 0.0.0.0:8001   # http://localhost:8001/admin/

# --- frontend ---
cd ../frontend && npm install && npm run dev
```

In the dashboard, tick **"Use Python API"** on the Clusters / Brief tabs to route
through the backend (and its higher-quality embeddings).

### 3. Everything via Docker

```bash
docker compose up --build
# frontend  → http://localhost:8080
# FastAPI   → http://localhost:8000/docs
# Django    → http://localhost:8001/admin/
```

### Higher-quality mode (optional extras)

```bash
pip install -r backend/requirements-optional.txt   # sentence-transformers, selenium, GA4
```

With `sentence-transformers` installed, clustering automatically switches from
TF-IDF to local Hugging Face embeddings. With Selenium + Chrome, crawls can
render JavaScript. Neither is required.

## CLI

RankLens ships Django management commands:

```bash
# Crawl + audit a real site straight from the terminal:
python manage.py audit_site https://example.com --name "Example" --max-pages 10

# Load demo data (offline):
python manage.py seed_demo
```

## API

FastAPI serves interactive docs at `/docs`. Key endpoints:

| Method | Path | Body | Returns |
| --- | --- | --- | --- |
| `POST` | `/audit/url` | `{ "url": "https://…" }` | Full page audit + score + issues |
| `POST` | `/audit/html` | `{ "html": "<html>…" }` | Audit of raw HTML (no network) |
| `POST` | `/crawl` | `{ "url", "max_pages", "max_depth" }` | Multi-page audit with average score |
| `POST` | `/cluster` | `{ "keywords": [...], "threshold" }` | Topical clusters + backend used |
| `POST` | `/brief` | `{ "target_keyword", "related_keywords" }` | Content brief + Markdown |

The Django app additionally exposes a persistent JSON API under `/api/`
(projects, crawls, keyword sets, briefs) and the full Django admin.

Example:

```bash
curl -s localhost:8000/cluster -H 'Content-Type: application/json' \
  -d '{"keywords":["best running shoes","running shoes review","sourdough recipe","sourdough starter"],"threshold":0.2}'
```

## How the SEO score works

Each page starts at 100. Findings deduct points by severity — `critical` −25,
`warning` −10, `info` −3 — and the score is clamped to `[0, 100]`. Checks
include missing/short/long `<title>` and meta description, missing or multiple
`<h1>`, thin content, images without `alt`, missing viewport / canonical /
`lang` / Open Graph, and a `noindex` guard. Thresholds live in
[`backend/seo/audit.py`](backend/seo/audit.py) and are easy to tune.

## Testing

```bash
cd backend
python -m pytest -q          # 31 tests: engine + FastAPI + Django integration
python manage.py check       # Django system checks
```

The engine tests force the pure-Python clustering backend so they pass
**without** any ML libraries installed. The FastAPI and Django tests skip
themselves cleanly if their frameworks are absent, so the core suite runs
anywhere. CI (see [`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs
the full suite on Python 3.11 & 3.12 and builds the React app.

## Project layout

```
ranklens/
├── backend/
│   ├── seo/                # pure engine: crawler, audit, clustering, briefs, adapters
│   ├── core/               # Django app: models, admin, JSON API, mgmt commands
│   ├── api/                # FastAPI service (stateless analysis API)
│   ├── ranklens_project/   # Django settings / urls / wsgi / asgi
│   ├── tests/              # pytest suite (offline)
│   └── requirements*.txt
├── frontend/               # React + Vite + TS + Tailwind dashboard
│   └── src/{components,lib} # UI + in-browser engine mirrors
├── docker-compose.yml
└── .github/workflows/ci.yml
```

## Roadmap

- Persisted crawl scheduling & diffing (track score changes over time)
- SERP-position tracking via the optional adapters
- PDF export of audits and briefs
- Internal-link graph visualisation

## License

MIT © 2026 xj16. See [LICENSE](LICENSE).
