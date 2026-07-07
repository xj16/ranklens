"""Smoke tests for the FastAPI service. Skipped cleanly if FastAPI/httpx are
not installed, so the pure-engine suite still runs everywhere."""

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

import api.main as main  # noqa: E402
from api.main import app  # noqa: E402

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Clear the per-IP bucket before each test so ordering never trips the
    shared limiter (all TestClient requests share one client IP)."""
    main._hits.clear()
    yield
    main._hits.clear()


def test_root_reports_service():
    r = client.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "ranklens-api"
    assert "adapters" in body


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_audit_html_endpoint():
    html = ('<html lang="en"><head>'
            '<title>A Reasonable Title For Testing The Auditor Here</title>'
            '<meta name="description" content="'
            + "x" * 120 + '">'
            '<meta name="viewport" content="width=device-width">'
            '</head><body><h1>Hello</h1><p>'
            + " ".join(["word"] * 400) + '</p></body></html>')
    r = client.post("/audit/html", json={"html": html, "url": "https://x.com"})
    assert r.status_code == 200
    data = r.json()
    assert data["title"].startswith("A Reasonable Title")
    assert data["score"] > 70
    assert data["word_count"] > 300


def test_cluster_endpoint():
    r = client.post("/cluster", json={
        "keywords": ["running shoes", "best running shoes",
                     "sourdough recipe", "sourdough bread"],
        "backend": "builtin",
        "threshold": 0.2,
    })
    assert r.status_code == 200
    data = r.json()
    assert data["backend_used"] == "builtin"
    assert data["cluster_count"] >= 2


def test_brief_endpoint_includes_markdown():
    r = client.post("/brief", json={
        "target_keyword": "content marketing",
        "related_keywords": ["content strategy", "blogging"],
    })
    assert r.status_code == 200
    data = r.json()
    assert data["target_keyword"] == "content marketing"
    assert "# Content Brief" in data["markdown"]
    assert len(data["outline"]) >= 5


def test_cluster_validation_rejects_bad_threshold():
    r = client.post("/cluster", json={"keywords": ["a"], "threshold": 5})
    assert r.status_code == 422


def test_cluster_validation_rejects_empty_keywords():
    r = client.post("/cluster", json={"keywords": []})
    assert r.status_code == 422


# --------------------------------------------------------------------------- #
# new: cluster quality fields (cohesion, linkage, suggested threshold)
# --------------------------------------------------------------------------- #
def test_cluster_reports_cohesion_and_suggested_threshold():
    r = client.post("/cluster", json={
        "keywords": ["running shoes", "best running shoes",
                     "sourdough recipe", "sourdough bread"],
        "backend": "builtin", "threshold": 0.2, "linkage": "average",
    })
    assert r.status_code == 200
    data = r.json()
    assert data["linkage"] == "average"
    assert "suggested_threshold" in data
    assert all("cohesion" in c for c in data["clusters"])


def test_cluster_rejects_bad_linkage():
    r = client.post("/cluster", json={"keywords": ["a", "b"],
                                     "linkage": "bogus"})
    assert r.status_code == 422


# --------------------------------------------------------------------------- #
# new: SSRF guard on network endpoints
# --------------------------------------------------------------------------- #
def test_audit_url_blocks_loopback():
    r = client.post("/audit/url", json={"url": "http://127.0.0.1/"})
    assert r.status_code == 400
    assert "non-public" in r.json()["detail"].lower()


def test_crawl_blocks_private_network():
    r = client.post("/crawl", json={"url": "http://169.254.169.254/"})
    assert r.status_code == 400


# --------------------------------------------------------------------------- #
# new: crawl returns an internal-link graph (crawler mocked, offline)
# --------------------------------------------------------------------------- #
def test_crawl_returns_link_graph(monkeypatch):
    from seo import crawler
    from seo.crawler import CrawlResult

    def fake_crawl_site(start_url, **kwargs):
        session = crawler.CrawlSession(start_url=start_url)
        root = CrawlResult(start_url, 200,
                          '<html><head><title>Home Page Title Here OK</title>'
                          '</head><body><h1>Home</h1>'
                          '<a href="/a">a</a></body></html>')
        root.depth = 0
        root.links = [start_url.rstrip("/") + "/a"]
        leaf = CrawlResult(start_url.rstrip("/") + "/a", 200,
                          '<html><head><title>Leaf Page Title Here OK</title>'
                          '</head><body><h1>Leaf</h1></body></html>')
        leaf.depth = 1
        leaf.links = []
        session.pages = [root, leaf]
        return session

    monkeypatch.setattr("api.main.crawl_site", fake_crawl_site)
    monkeypatch.setattr("api.main.is_safe_public_url", lambda u: True)
    r = client.post("/crawl", json={"url": "https://ex.com", "max_pages": 5})
    assert r.status_code == 200
    data = r.json()
    assert data["pages_crawled"] == 2
    assert "link_graph" in data
    assert data["link_graph"]["node_count"] == 2
    # the leaf has no outgoing links -> a dead-end issue is surfaced
    assert any(i["code"] == "link.dead_end" for i in data["link_issues"])


# --------------------------------------------------------------------------- #
# new: competitor-aware briefs (competitor audits mocked, offline)
# --------------------------------------------------------------------------- #
def test_brief_with_competitor_urls(monkeypatch):
    from seo.audit import PageAudit

    def fake_audit_page(url, **kwargs):
        a = PageAudit(url=url, title="Kettlebell Guide", word_count=1800)
        a.h2 = ["Kettlebell Swings", "Turkish Getups"]
        return a

    monkeypatch.setattr("api.main.audit_page", fake_audit_page)
    monkeypatch.setattr("api.main.is_safe_public_url", lambda u: True)
    r = client.post("/brief", json={
        "target_keyword": "kettlebell workout",
        "related_keywords": ["https://a.com/guide", "kettlebell form"],
    })
    assert r.status_code == 200
    data = r.json()
    assert data["competitors_analyzed"]
    assert data["competitors_analyzed"][0]["word_count"] == 1800
    # data-driven word count target, not the 1200 default
    assert data["target_word_count"] != 1200


# --------------------------------------------------------------------------- #
# new: rate limiting
# --------------------------------------------------------------------------- #
def test_rate_limit_returns_429(monkeypatch):
    import api.main as main
    # tighten the limit and clear the bucket for a deterministic test
    monkeypatch.setattr(main, "RATE_LIMIT", 3)
    main._hits.clear()
    ok = 0
    limited = 0
    for _ in range(6):
        resp = client.post("/cluster", json={"keywords": ["a", "b"],
                                            "backend": "builtin"})
        if resp.status_code == 429:
            limited += 1
        else:
            ok += 1
    assert ok == 3
    assert limited == 3
    main._hits.clear()


# --------------------------------------------------------------------------- #
# new: optional bearer-token auth
# --------------------------------------------------------------------------- #
def test_auth_required_when_token_set(monkeypatch):
    monkeypatch.setenv("RANKLENS_API_TOKEN", "s3cret")
    # missing token -> 401
    r = client.post("/cluster", json={"keywords": ["a", "b"],
                                     "backend": "builtin"})
    assert r.status_code == 401
    # correct token -> ok
    r = client.post("/cluster", json={"keywords": ["a", "b"],
                                     "backend": "builtin"},
                   headers={"Authorization": "Bearer s3cret"})
    assert r.status_code == 200
