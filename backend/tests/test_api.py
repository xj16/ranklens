"""Smoke tests for the FastAPI service. Skipped cleanly if FastAPI/httpx are
not installed, so the pure-engine suite still runs everywhere."""

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from api.main import app  # noqa: E402

client = TestClient(app)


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
