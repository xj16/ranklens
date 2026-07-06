"""FastAPI service — the interactive API the React dashboard talks to.

It exposes the pure ``seo`` engine over HTTP with Pydantic-validated request
bodies. It is completely stateless and needs no database, so it starts fast
and is trivial to deploy alongside (or instead of) the Django service. The
Django app owns persistence/admin; this app owns the low-latency analysis
endpoints the frontend hits directly.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# make the sibling ``seo`` package importable whether run from repo root or /backend
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from seo import __version__ as engine_version  # noqa: E402
from seo.adapters import available_adapters  # noqa: E402
from seo.audit import audit_html, audit_page  # noqa: E402
from seo.briefs import draft_brief  # noqa: E402
from seo.clustering import cluster_keywords  # noqa: E402
from seo.crawler import crawl_site, normalize_url  # noqa: E402

app = FastAPI(
    title="RankLens API",
    version=engine_version,
    description="Open-source SEO & content intelligence — offline-first.",
)

_origins = os.environ.get(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
).split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- #
# request/response models
# --------------------------------------------------------------------------- #
class AuditURLRequest(BaseModel):
    url: str = Field(..., examples=["https://example.com"])
    render_js: bool = False


class AuditHTMLRequest(BaseModel):
    html: str
    url: str = ""


class CrawlRequest(BaseModel):
    url: str
    max_pages: int = Field(10, ge=1, le=100)
    max_depth: int = Field(2, ge=0, le=5)
    render_js: bool = False


class ClusterRequest(BaseModel):
    keywords: list[str]
    threshold: float = Field(0.35, ge=0.0, le=1.0)
    backend: str = "auto"


class BriefRequest(BaseModel):
    target_keyword: str
    related_keywords: list[str] = []
    use_ollama: bool = False


# --------------------------------------------------------------------------- #
# routes
# --------------------------------------------------------------------------- #
@app.get("/")
def root():
    return {
        "service": "ranklens-api",
        "engine_version": engine_version,
        "adapters": available_adapters(),
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/audit/url")
def audit_url_endpoint(req: AuditURLRequest):
    return audit_page(normalize_url(req.url), render_js=req.render_js).as_dict()


@app.post("/audit/html")
def audit_html_endpoint(req: AuditHTMLRequest):
    return audit_html(req.html, url=req.url).as_dict()


@app.post("/crawl")
def crawl_endpoint(req: CrawlRequest):
    session = crawl_site(
        normalize_url(req.url),
        max_pages=req.max_pages,
        max_depth=req.max_depth,
        render_js=req.render_js,
    )
    pages = []
    scores = []
    for page in session.pages:
        if not page.ok:
            pages.append({"url": page.url, "error": page.error or page.status})
            continue
        audit = audit_html(page.html, url=page.url).as_dict()
        scores.append(audit["score"])
        pages.append(audit)
    return {
        "start_url": session.start_url,
        "pages_crawled": len(session.pages),
        "average_score": round(sum(scores) / len(scores), 1) if scores else None,
        "pages": pages,
    }


@app.post("/cluster")
def cluster_endpoint(req: ClusterRequest):
    clusters, backend = cluster_keywords(
        req.keywords, threshold=req.threshold, backend=req.backend)
    return {
        "backend_used": backend,
        "cluster_count": len(clusters),
        "clusters": [c.as_dict() for c in clusters],
    }


@app.post("/brief")
def brief_endpoint(req: BriefRequest):
    brief = draft_brief(
        req.target_keyword,
        related_keywords=req.related_keywords,
        use_ollama=req.use_ollama,
    )
    data = brief.as_dict()
    data["markdown"] = brief.to_markdown()
    return data
