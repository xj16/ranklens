<h1 align="center">RankLens</h1>

<p align="center">
  <strong>Open-source SEO &amp; content-intelligence dashboard — a free, self-hosted, 100% offline alternative to a Semrush seat.</strong>
</p>

<p align="center">
  Crawl a site, audit on-page SEO, map its internal-link graph, cluster keywords with local embeddings, and draft competitor-aware content briefs — with your data never leaving your machine and <em>no API keys required</em>.
</p>

<p align="center">
  <a href="https://github.com/xj16/ranklens/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/xj16/ranklens/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <img alt="coverage" src="https://img.shields.io/badge/backend%20coverage-84%25-brightgreen.svg">
  <a href="https://xj16.github.io/ranklens/"><img alt="Live demo" src="https://img.shields.io/badge/live%20demo-GitHub%20Pages-2563eb.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776ab.svg">
  <img alt="React 18 + Vite" src="https://img.shields.io/badge/react-18%20%2B%20vite-61dafb.svg">
</p>

<p align="center">
  <em>Django + FastAPI backend · React + Vite + TypeScript frontend · local ML · zero paid services</em>
</p>

> **[▶ Try the live demo](https://xj16.github.io/ranklens/)** — the whole dashboard runs client-side, so audit / site-report / clustering / briefs all work in your browser with no backend.

---

## Why

Keyword research, on-page auditing, and content planning tools are powerful but
expensive and cloud-locked. RankLens does the core 80% of that work on your own
machine, for free, with your data never leaving your laptop:

- **No subscription.** Everything runs locally.
- **No API keys.** Optional Semrush / GA4 adapters are *bring-your-own-key* and never required.
- **No lock-in.** Plain Python + a small React app you can read in an afternoon.
- **Privacy-first.** Keyword lists and crawl data stay on your box.

If you *do* have a local LLM (Ollama) or the heavy ML extras installed, RankLens
transparently uses them for higher-quality output — but it degrades gracefully to
lightweight, dependency-free implementations when they're absent.

## Features

| Feature | What it does | Offline? |
| --- | --- | --- |
| **On-page audit** | Parses a page and scores it 0–100 across title, meta, headings, content depth, images/alt, canonical, viewport, Open Graph, schema.org, `noindex`, and more — with prioritized, actionable issues. | ✅ Always |
| **Site report** | Crawls a whole site and *visualizes* it: score gauge, score-distribution histogram, an issue-frequency **heatmap**, a **score-over-time** line chart, a sortable page table, and the internal-link graph — all dependency-free inline SVG. | ✅ (crawl needs network) |
| **Internal-link graph** | Aggregates crawled links into a directed graph and flags **orphan pages** (no inbound links), **dead-ends** (no outbound links), **click-depth** from the homepage, and a simple **PageRank** — rendered as an interactive node-link diagram. | ✅ Always |
| **Keyword clustering** | Groups a flat keyword list into topical clusters with a live **cluster map** and threshold slider. Single / average / complete **linkage**, a per-cluster **cohesion** score, and 1–3 word labels. Local **Hugging Face** embeddings when available, TF-IDF fallback otherwise. | ✅ Always |
| **Competitor-aware briefs** | Drafts a title, meta, H2 outline, key terms, questions and a **data-driven word-count target** mined from competitor pages you supply — exportable as Markdown. Optional local **Ollama** polish. | ✅ Always |
| **BYO-key adapters** | Optional Semrush & GA4 connectors for extra data. Inert (and free) unless you supply your own key. | n/a |

## Architecture

<p align="center">
  <img src="docs/architecture.svg" alt="RankLens architecture" width="820">
</p>

**Two backends, one engine.** The `seo/` package is a pure, import-safe Python
library with no framework dependencies. Both **FastAPI** (low-latency, stateless
analysis for the frontend) and **Django** (persistence, admin, management
commands) call into it. The React app ships a faithful **TypeScript mirror** of
the same engine, so the dashboard is fully useful with no backend running — and
that "faithful mirror" claim is enforced by cross-language **parity tests** (the
browser code must reproduce the Python engine byte-for-byte on shared fixtures).

## Tech stack

- **Backend:** Python 3.11+, **Django 5**, **FastAPI**, Pydantic, `requests`, **Selenium** (optional JS rendering)
- **Machine learning:** **scikit-learn** + NumPy (TF-IDF), **Hugging Face** `sentence-transformers` (optional local embeddings)
- **Database:** **PostgreSQL** in production (via `psycopg2`), SQLite for zero-config local dev
- **Frontend:** **React 18**, **Vite**, **TypeScript** (strict), **TailwindCSS**, dependency-free inline-SVG charts
- **Tooling:** pytest + pytest-cov + pytest-django, **Vitest**, Docker Compose, **GitHub Actions** CI (coverage-gated)
- **Optional LLM:** local **Ollama** for content-brief polishing (never required)

## Quick start

### 1. The dashboard alone (no backend)

The dashboard ships a client-side mirror of the engine, so you can just run the
frontend — audit, site report (with a bundled demo crawl), clusters and briefs
all work offline:

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
```

### 2. Full stack (Django + FastAPI + React)

```bash
# --- backend ---
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed_demo                # optional demo data

uvicorn api.main:app --reload --port 8000 # FastAPI  → http://localhost:8000/docs
python manage.py runserver 0.0.0.0:8001   # Django   → http://localhost:8001/admin/

# --- frontend ---
cd ../frontend && npm install && npm run dev
```

Enter a URL in the **Site Report** tab (or tick **"Use Python API"** on the
Clusters / Brief tabs) to route through the backend and its higher-quality
embeddings and live crawler.

### 3. Everything via Docker

```bash
docker compose up --build                  # the full stack
docker compose --profile demo up --build   # + seed realistic demo data
# frontend  → http://localhost:8080   (proxies /api/ → FastAPI, /django/ → Django)
# FastAPI   → http://localhost:8000/docs
# Django    → http://localhost:8001/admin/
```

### Higher-quality mode (optional extras)

```bash
pip install -r backend/requirements-optional.txt   # sentence-transformers, selenium, GA4
```

With `sentence-transformers` installed, clustering switches from TF-IDF to local
Hugging Face embeddings. With Selenium + Chrome, crawls can render JavaScript.
Neither is required.

## Live demo & static deploy

The dashboard builds to a **standalone static bundle** (relative base path) that
runs with zero backend — audit, site report, clustering and briefs all execute
client-side:

```bash
cd frontend
npm run build:demo          # → frontend/dist  (relative-path bundle)
npm run preview             # serve it locally
```

The [`Deploy static demo`](.github/workflows/pages.yml) workflow publishes this
bundle to GitHub Pages. To turn it on: enable Pages under **Settings → Pages →
Source: GitHub Actions**, then set the repo variable **`PAGES_ENABLED=true`**
(the workflow skips on push until you opt in, so it never shows a spurious
failure). The demo then lives at `https://xj16.github.io/ranklens/`. The main CI
already builds this same bundle on every push, so the demo is always known-good.

## API

FastAPI serves interactive docs at `/docs`. Key endpoints:

| Method | Path | Body | Returns |
| --- | --- | --- | --- |
| `POST` | `/audit/url` | `{ "url" }` | Full page audit + score + issues (SSRF-guarded) |
| `POST` | `/audit/html` | `{ "html" }` | Audit of raw HTML (no network) |
| `POST` | `/crawl` | `{ "url", "max_pages", "max_depth" }` | Multi-page audit + **internal-link graph** + link issues |
| `POST` | `/cluster` | `{ "keywords", "threshold", "linkage" }` | Clusters + cohesion + suggested threshold |
| `POST` | `/brief` | `{ "target_keyword", "related_keywords" }` | Brief + Markdown; http(s) `related_keywords` are audited as competitors |

The Django app additionally exposes a persistent JSON API under `/api/`
(projects, crawls with stored link graphs, keyword sets, briefs, and a
**score-history** series at `/api/projects/<id>/history/`) plus the full admin.

```bash
curl -s localhost:8000/cluster -H 'Content-Type: application/json' \
  -d '{"keywords":["best running shoes","running shoes review","sourdough recipe","sourdough starter"],"threshold":0.2,"linkage":"average"}'
```

## Security & production hardening

RankLens ships safe defaults and opt-in hardening (see [`.env.example`](.env.example)):

- **SSRF guard** on every network-touching endpoint (`/audit/url`, `/crawl`, and
  the Django audit/crawl views): blocks non-http(s) schemes and any host that
  resolves to loopback / private / link-local (cloud-metadata `169.254.169.254`)
  / reserved ranges — and re-checks the target **after redirects**.
- **Response-size cap** (5 MB) with streamed reads so a hostile server can't
  exhaust memory.
- **Per-IP rate limiting** on write endpoints (`RANKLENS_RATE_LIMIT` /
  `_WINDOW`), on both FastAPI and Django.
- **Optional bearer-token auth** (`RANKLENS_API_TOKEN`) — inert by default,
  gating writes when set.
- **Explicit CORS allow-list** (no invalid `allow_credentials` + `*` combo).
- **Safe Django defaults** — `ALLOWED_HOSTS` is required (not `*`) once
  `DEBUG=0`; opt-in TLS/HSTS/secure cookies via `DJANGO_SECURE=1`.

## How the SEO score works

Each page starts at 100. Findings deduct points by severity — `critical` −25,
`warning` −10, `info` −3 — and the score is clamped to `[0, 100]`. Checks include
missing/short/long `<title>` and meta description, missing or multiple `<h1>`,
thin content, images without `alt`, missing viewport / canonical / `lang` /
Open Graph, a `noindex` guard, and now link-structure issues (orphan / dead-end /
deep pages). Thresholds live in [`backend/seo/audit.py`](backend/seo/audit.py).

## Testing

```bash
# backend — 90 tests: engine, crawler, SSRF, link graph, FastAPI, Django
cd backend && python -m pytest --cov --cov-report=term-missing

# frontend — Vitest incl. cross-language parity vs the Python engine
cd frontend && npm test
```

The engine tests force the pure-Python clustering backend so they pass **without**
any ML libraries installed. The FastAPI/Django tests skip cleanly if their
frameworks are absent, so the core suite runs anywhere. CI runs the full suite on
Python 3.11 & 3.12, gates backend coverage at **≥80%**, runs Vitest, and builds
the React app + the static demo bundle. Regenerate the parity fixtures with
`python backend/tests/generate_parity_fixtures.py` (CI fails if they drift).

## CLI

```bash
python manage.py audit_site https://example.com --name "Example" --max-pages 10
python manage.py seed_demo
```

## Project layout

```
ranklens/
├── backend/
│   ├── seo/                # pure engine: crawler, audit, clustering, linkgraph, briefs, adapters
│   ├── core/               # Django app: models, admin, JSON API, middleware, mgmt commands
│   ├── api/                # FastAPI service (stateless analysis API)
│   ├── ranklens_project/   # Django settings / urls / wsgi / asgi
│   ├── tests/              # pytest suite + parity-fixture generator
│   └── requirements*.txt
├── frontend/               # React + Vite + TS + Tailwind dashboard
│   └── src/{components,components/charts,lib,lib/__tests__}
├── docs/architecture.svg
├── docker-compose.yml
└── .github/workflows/      # ci.yml + pages.yml (static demo deploy)
```

## Roadmap

- SERP-position tracking via the optional adapters
- PDF export of audits and briefs
- Scheduled recurring crawls with alerting on score regressions

## License

MIT © 2026 xj16. See [LICENSE](LICENSE).
