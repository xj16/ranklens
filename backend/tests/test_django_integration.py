"""Django integration tests. Skipped cleanly if pytest-django is absent."""

import pytest

pytest.importorskip("django")
pytest.importorskip("pytest_django")

from core.models import Brief, Cluster, KeywordSet, Project  # noqa: E402
from core.services import (cluster_and_store, draft_and_store)  # noqa: E402


@pytest.mark.django_db
def test_project_and_cluster_persistence():
    project = Project.objects.create(name="Demo", root_url="https://example.com")
    kset = cluster_and_store(
        project, "My keywords",
        ["running shoes", "best running shoes for men",
         "sourdough bread recipe", "sourdough starter"],
        threshold=0.2,
    )
    assert isinstance(kset, KeywordSet)
    assert kset.backend_used in {"embeddings", "sklearn", "builtin"}
    assert Cluster.objects.filter(keyword_set=kset).count() >= 2
    # sizes stored correctly
    total = sum(c.size for c in kset.clusters.all())
    assert total == 4


@pytest.mark.django_db
def test_draft_and_store_brief():
    project = Project.objects.create(name="Demo", root_url="https://example.com")
    brief = draft_and_store(project, "keyword research",
                           related_keywords=["seo tools"])
    assert isinstance(brief, Brief)
    assert brief.payload["target_keyword"] == "keyword research"
    assert Brief.objects.filter(project=project).count() == 1


@pytest.mark.django_db
def test_projects_api_roundtrip(client):
    resp = client.post(
        "/api/projects/",
        data='{"name": "API Project", "root_url": "https://example.org"}',
        content_type="application/json",
    )
    assert resp.status_code == 201
    pid = resp.json()["id"]

    listing = client.get("/api/projects/")
    assert listing.status_code == 200
    assert any(p["id"] == pid for p in listing.json()["projects"])


@pytest.mark.django_db
def test_cluster_api_endpoint(client):
    project = Project.objects.create(name="X", root_url="https://x.com")
    resp = client.post(
        f"/api/projects/{project.id}/cluster/",
        data='{"keywords": ["a b c", "a b d", "z y x"], "threshold": 0.2}',
        content_type="application/json",
    )
    assert resp.status_code == 201
    assert "clusters" in resp.json()


@pytest.mark.django_db
def test_status_endpoint(client):
    resp = client.get("/api/status/")
    assert resp.status_code == 200
    assert resp.json()["service"] == "ranklens-django"
    assert "adapters" in resp.json()


# --------------------------------------------------------------------------- #
# new: SSRF guard on the write endpoints
# --------------------------------------------------------------------------- #
@pytest.mark.django_db
def test_quick_audit_blocks_loopback(client):
    resp = client.post(
        "/api/audit/",
        data='{"url": "http://127.0.0.1/"}',
        content_type="application/json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_crawl_blocks_private_root(client):
    project = Project.objects.create(name="Local", root_url="http://10.0.0.1/")
    resp = client.post(f"/api/projects/{project.id}/crawl/",
                      data="{}", content_type="application/json")
    assert resp.status_code == 400


# --------------------------------------------------------------------------- #
# new: crawl persistence stores a link graph + score-history endpoint
# --------------------------------------------------------------------------- #
@pytest.mark.django_db
def test_run_crawl_persists_link_graph(monkeypatch):
    from core import services
    from seo.crawler import CrawlResult, CrawlSession

    def fake_crawl_site(start_url, **kwargs):
        s = CrawlSession(start_url=start_url)
        root = CrawlResult(start_url, 200,
                          "<html><head><title>Home Title Long Enough OK</title>"
                          "</head><body><h1>Home</h1>"
                          "<a href='/a'>a</a></body></html>")
        root.depth = 0
        root.links = [start_url.rstrip("/") + "/a"]
        leaf = CrawlResult(start_url.rstrip("/") + "/a", 200,
                          "<html><head><title>Leaf Title Long Enough OK</title>"
                          "</head><body><h1>Leaf</h1></body></html>")
        leaf.depth = 1
        leaf.links = []
        s.pages = [root, leaf]
        return s

    monkeypatch.setattr(services, "crawl_site", fake_crawl_site)
    project = Project.objects.create(name="G", root_url="https://ex.com")
    crawl = services.run_crawl(project, max_pages=5)
    assert crawl.status == "done"
    assert crawl.link_graph["node_count"] == 2
    # dead-end link issue was folded into the leaf's page result
    leaf_page = crawl.pages.get(url="https://ex.com/a")
    assert any(i["code"] == "link.dead_end" for i in leaf_page.issues)


@pytest.mark.django_db
def test_project_history_series_and_delta(client, monkeypatch):
    from core import services
    from seo.crawler import CrawlResult, CrawlSession

    scores = iter([("Home", 90), ("Home", 60)])  # two crawls, score drops

    def fake_crawl_site(start_url, **kwargs):
        s = CrawlSession(start_url=start_url)
        # vary the html so the average score differs between runs
        title, score = next(scores)
        body = "<h1>Home</h1>" + ("<p>%s</p>" % (" ".join(["w"] * 400))
                                   if score > 70 else "<img src=x>")
        r = CrawlResult(start_url, 200,
                       f"<html><head><title>{title} Title Long Enough</title>"
                       f"</head><body>{body}</body></html>")
        r.depth = 0
        r.links = []
        s.pages = [r]
        return s

    monkeypatch.setattr(services, "crawl_site", fake_crawl_site)
    project = Project.objects.create(name="H", root_url="https://ex.com")
    services.run_crawl(project)
    services.run_crawl(project)

    resp = client.get(f"/api/projects/{project.id}/history/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["crawl_count"] == 2
    assert len(data["series"]) == 2
    assert data["latest_delta"] is not None


# --------------------------------------------------------------------------- #
# new: rate limiting + optional token middleware
# --------------------------------------------------------------------------- #
@pytest.mark.django_db
def test_rate_limit_middleware(client, settings):
    # tighten via settings so the middleware instance picks it up on init
    from core.middleware import RateLimitMiddleware
    mw = RateLimitMiddleware(lambda req: __import__("django.http", fromlist=["JsonResponse"]).JsonResponse({"ok": True}))
    mw.limit = 2
    mw.window = 60

    class Req:
        method = "POST"
        path = "/api/projects/"
        META = {"REMOTE_ADDR": "9.9.9.9"}

    r1 = mw(Req())
    r2 = mw(Req())
    r3 = mw(Req())
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 429


@pytest.mark.django_db
def test_api_token_middleware_blocks_without_token():
    from django.http import JsonResponse

    from core.middleware import ApiTokenMiddleware
    mw = ApiTokenMiddleware(lambda req: JsonResponse({"ok": True}))
    mw.token = "s3cret"

    class Req:
        method = "POST"
        path = "/api/projects/"
        META: dict = {}

    blocked = mw(Req())
    assert blocked.status_code == 401

    class ReqAuthed(Req):
        META = {"HTTP_AUTHORIZATION": "Bearer s3cret"}

    ok = mw(ReqAuthed())
    assert ok.status_code == 200
