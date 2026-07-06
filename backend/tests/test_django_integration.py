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
