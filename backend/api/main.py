"""FastAPI service — the interactive API the React dashboard talks to.

It exposes the pure ``seo`` engine over HTTP with Pydantic-validated request
bodies. It is completely stateless and needs no database, so it starts fast
and is trivial to deploy alongside (or instead of) the Django service. The
Django app owns persistence/admin; this app owns the low-latency analysis
endpoints the frontend hits directly.

Production hardening (see the README "Security" section):

* CORS is restricted to an explicit allow-list; ``allow_credentials`` is only
  enabled when the origins are not the ``*`` wildcard (the two are an invalid
  combination the browser rejects).
* The two network-touching endpoints (``/audit/url``, ``/crawl``) run every
  target through an SSRF guard that blocks private/loopback/link-local hosts.
* A lightweight per-IP token-bucket rate limiter protects every ``POST``.
* An optional bearer-token auth hook (enabled by setting ``RANKLENS_API_TOKEN``)
  gates the analysis endpoints without forcing auth on by default.
"""

from __future__ import annotations

import hmac
import os
import sys
import time
from collections import defaultdict, deque
from pathlib import Path

# make the sibling ``seo`` package importable whether run from repo root or /backend
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import Depends, FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from seo import __version__ as engine_version  # noqa: E402
from seo.adapters import available_adapters  # noqa: E402
from seo.audit import audit_html, audit_page  # noqa: E402
from seo.briefs import draft_brief  # noqa: E402
from seo.clustering import cluster_keywords, similarity_matrix, suggest_threshold  # noqa: E402
from seo.crawler import crawl_site, is_safe_public_url, normalize_url  # noqa: E402
from seo.linkgraph import build_link_graph, link_graph_issues  # noqa: E402

app = FastAPI(
    title="RankLens API",
    version=engine_version,
    description="Open-source SEO & content intelligence — offline-first.",
)

# --------------------------------------------------------------------------- #
# CORS — explicit allow-list. allow_credentials + "*" origins is invalid per
# the Fetch spec, so we only enable credentials for a concrete origin list.
# --------------------------------------------------------------------------- #
_origins = [o.strip() for o in os.environ.get(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
).split(",") if o.strip()]
_wildcard = "*" in _origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=not _wildcard,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


# --------------------------------------------------------------------------- #
# Rate limiting — a per-IP token bucket over a sliding window. Dependency-free
# and process-local (fine for a single-node deploy; front with nginx/Redis for
# a cluster). Configurable via RANKLENS_RATE_LIMIT (requests) / _WINDOW (secs).
# --------------------------------------------------------------------------- #
RATE_LIMIT = int(os.environ.get("RANKLENS_RATE_LIMIT", "60"))
RATE_WINDOW = float(os.environ.get("RANKLENS_RATE_WINDOW", "60"))
_hits: dict[str, deque[float]] = defaultdict(deque)


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.method == "POST" and RATE_LIMIT > 0:
        ip = _client_ip(request)
        now = time.monotonic()
        bucket = _hits[ip]
        cutoff = now - RATE_WINDOW
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT:
            retry = max(1, int(bucket[0] + RATE_WINDOW - now))
            return JSONResponse(
                {"detail": "Rate limit exceeded. Slow down."},
                status_code=429,
                headers={"Retry-After": str(retry)},
            )
        bucket.append(now)
    return await call_next(request)


# --------------------------------------------------------------------------- #
# Optional bearer-token auth. Inert unless RANKLENS_API_TOKEN is set, so the
# app stays zero-config for local/demo use but can be locked down in prod.
# --------------------------------------------------------------------------- #
def require_token(authorization: str | None = Header(default=None)) -> None:
    expected = os.environ.get("RANKLENS_API_TOKEN")
    if not expected:
        return  # auth disabled
    # constant-time compare to avoid leaking the token via response timing
    if not authorization or not hmac.compare_digest(
            authorization, f"Bearer {expected}"):
        raise HTTPException(status_code=401, detail="Invalid or missing API token.")


# --------------------------------------------------------------------------- #
# request/response models
# --------------------------------------------------------------------------- #
class AuditURLRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048,
                     examples=["https://example.com"])
    render_js: bool = False


class AuditHTMLRequest(BaseModel):
    html: str = Field(..., max_length=5_000_000)
    url: str = Field("", max_length=2048)


class CrawlRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)
    max_pages: int = Field(10, ge=1, le=100)
    max_depth: int = Field(2, ge=0, le=5)
    render_js: bool = False


class ClusterRequest(BaseModel):
    keywords: list[str] = Field(..., min_length=1, max_length=2000)
    threshold: float = Field(0.35, ge=0.0, le=1.0)
    backend: str = "auto"
    linkage: str = Field("average", pattern="^(single|average|complete)$")


class BriefRequest(BaseModel):
    target_keyword: str = Field(..., min_length=1, max_length=300)
    related_keywords: list[str] = Field(default_factory=list, max_length=500)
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
        "auth_required": bool(os.environ.get("RANKLENS_API_TOKEN")),
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/audit/url", dependencies=[Depends(require_token)])
def audit_url_endpoint(req: AuditURLRequest):
    url = normalize_url(req.url)
    if not is_safe_public_url(url):
        raise HTTPException(
            status_code=400,
            detail="Refusing to fetch a non-public or unsupported URL.")
    return audit_page(url, render_js=req.render_js).as_dict()


@app.post("/audit/html", dependencies=[Depends(require_token)])
def audit_html_endpoint(req: AuditHTMLRequest):
    return audit_html(req.html, url=req.url).as_dict()


@app.post("/crawl", dependencies=[Depends(require_token)])
def crawl_endpoint(req: CrawlRequest):
    url = normalize_url(req.url)
    if not is_safe_public_url(url):
        raise HTTPException(
            status_code=400,
            detail="Refusing to crawl a non-public or unsupported URL.")
    session = crawl_site(
        url,
        max_pages=req.max_pages,
        max_depth=req.max_depth,
        render_js=req.render_js,
    )
    pages = []
    scores = []
    graph_pages = []
    for page in session.pages:
        if not page.ok:
            pages.append({"url": page.url, "error": page.error or page.status})
            continue
        audit = audit_html(page.html, url=page.url).as_dict()
        audit["depth"] = page.depth
        scores.append(audit["score"])
        pages.append(audit)
        graph_pages.append({"url": page.url, "links": page.links,
                            "depth": page.depth})

    graph = build_link_graph(graph_pages, url)
    return {
        "start_url": session.start_url,
        "pages_crawled": len(session.pages),
        "average_score": round(sum(scores) / len(scores), 1) if scores else None,
        "pages": pages,
        "link_graph": graph.as_dict(),
        "link_issues": link_graph_issues(graph),
    }


@app.post("/cluster", dependencies=[Depends(require_token)])
def cluster_endpoint(req: ClusterRequest):
    clusters, backend = cluster_keywords(
        req.keywords, threshold=req.threshold, backend=req.backend,
        linkage=req.linkage)
    # a data-driven threshold suggestion for the same keyword set
    sim, _ = similarity_matrix(req.keywords, backend=req.backend)
    return {
        "backend_used": backend,
        "linkage": req.linkage,
        "cluster_count": len(clusters),
        "suggested_threshold": suggest_threshold(sim),
        "clusters": [c.as_dict() for c in clusters],
    }


@app.post("/brief", dependencies=[Depends(require_token)])
def brief_endpoint(req: BriefRequest):
    # Competitor URLs may be passed inline as related_keywords starting with
    # http(s):// — audit them so the brief's word-count target and key terms
    # become data-driven instead of the 1200 default. Guarded by SSRF checks.
    competitors = []
    plain_related = []
    for item in req.related_keywords:
        s = (item or "").strip()
        if s.lower().startswith(("http://", "https://")):
            if is_safe_public_url(normalize_url(s)):
                competitors.append(audit_page(normalize_url(s)))
        elif s:
            plain_related.append(s)

    brief = draft_brief(
        req.target_keyword,
        related_keywords=plain_related,
        competitors=competitors or None,
        use_ollama=req.use_ollama,
    )
    data = brief.as_dict()
    data["markdown"] = brief.to_markdown()
    data["competitors_analyzed"] = [
        {"url": c.url, "word_count": c.word_count, "title": c.title,
         "h2": c.h2}
        for c in competitors
    ]
    return data
