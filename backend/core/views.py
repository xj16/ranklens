"""Lightweight JSON API for the Django side.

Kept dependency-free (plain ``JsonResponse`` instead of DRF) so the Django
service boots with nothing beyond Django itself. The heavier interactive API
that the React app talks to lives in the FastAPI service (``api/``); these
endpoints expose the persisted project/crawl data and the offline analysis
primitives.
"""

from __future__ import annotations

import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from seo.adapters import available_adapters
from seo.crawler import is_safe_public_url, normalize_url

from .models import Brief, Crawl, KeywordSet, Project
from .services import (audit_single_url, cluster_and_store, draft_and_store,
                       run_crawl)


def _project_dict(p: Project) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "root_url": p.root_url,
        "created_at": p.created_at.isoformat(),
        "crawl_count": p.crawls.count(),
    }


def _crawl_dict(c: Crawl, *, with_pages: bool = False) -> dict:
    data = {
        "id": c.id,
        "project_id": c.project_id,
        "status": c.status,
        "pages_crawled": c.pages_crawled,
        "average_score": c.average_score,
        "started_at": c.started_at.isoformat(),
        "finished_at": c.finished_at.isoformat() if c.finished_at else None,
    }
    if with_pages:
        data["link_graph"] = c.link_graph
        data["pages"] = [
            {
                "url": pg.url,
                "score": pg.score,
                "title": pg.title,
                "word_count": pg.word_count,
                "issues": pg.issues,
                "signals": pg.signals,
            }
            for pg in c.pages.all()
        ]
    return data


def _load_body(request) -> dict:
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}


@require_http_methods(["GET"])
def status_view(_request):
    return JsonResponse({
        "service": "ranklens-django",
        "projects": Project.objects.count(),
        "adapters": available_adapters(),
    })


@csrf_exempt
@require_http_methods(["GET", "POST"])
def projects_view(request):
    if request.method == "GET":
        return JsonResponse(
            {"projects": [_project_dict(p) for p in Project.objects.all()]})
    body = _load_body(request)
    name = (body.get("name") or "").strip()
    root_url = (body.get("root_url") or "").strip()
    if not name or not root_url:
        return JsonResponse({"error": "name and root_url are required"}, status=400)
    project = Project.objects.create(name=name, root_url=root_url)
    return JsonResponse(_project_dict(project), status=201)


@require_http_methods(["GET"])
def project_detail(_request, project_id: int):
    project = get_object_or_404(Project, pk=project_id)
    data = _project_dict(project)
    data["crawls"] = [_crawl_dict(c) for c in project.crawls.all()]
    return JsonResponse(data)


@csrf_exempt
@require_http_methods(["POST"])
def crawl_project(request, project_id: int):
    project = get_object_or_404(Project, pk=project_id)
    if not is_safe_public_url(normalize_url(project.root_url)):
        return JsonResponse(
            {"error": "Project root URL is not a public, crawlable address."},
            status=400)
    body = _load_body(request)
    crawl = run_crawl(
        project,
        max_pages=max(1, min(100, int(body.get("max_pages", 15)))),
        max_depth=max(0, min(5, int(body.get("max_depth", 2)))),
        render_js=bool(body.get("render_js", False)),
    )
    return JsonResponse(_crawl_dict(crawl, with_pages=True), status=201)


@require_http_methods(["GET"])
def crawl_detail(_request, crawl_id: int):
    crawl = get_object_or_404(Crawl, pk=crawl_id)
    return JsonResponse(_crawl_dict(crawl, with_pages=True))


@require_http_methods(["GET"])
def project_history(_request, project_id: int):
    """Score-over-time series for a project: one point per completed crawl.

    Powers the roadmap's crawl-diffing / score-history line chart. Also reports
    the delta between the two most recent crawls so the UI can flag regressions.
    """

    project = get_object_or_404(Project, pk=project_id)
    crawls = list(
        project.crawls.filter(status="done").order_by("started_at"))
    series = [
        {
            "crawl_id": c.id,
            "started_at": c.started_at.isoformat(),
            "average_score": c.average_score,
            "pages_crawled": c.pages_crawled,
        }
        for c in crawls
    ]
    delta = None
    if len(series) >= 2:
        prev, last = series[-2], series[-1]
        if prev["average_score"] is not None and last["average_score"] is not None:
            delta = round(last["average_score"] - prev["average_score"], 1)
    return JsonResponse({
        "project_id": project.id,
        "name": project.name,
        "crawl_count": len(series),
        "latest_delta": delta,
        "series": series,
    })


@csrf_exempt
@require_http_methods(["POST"])
def quick_audit(request):
    body = _load_body(request)
    url = (body.get("url") or "").strip()
    if not url:
        return JsonResponse({"error": "url is required"}, status=400)
    if not is_safe_public_url(normalize_url(url)):
        return JsonResponse(
            {"error": "Refusing to fetch a non-public or unsupported URL."},
            status=400)
    return JsonResponse(audit_single_url(url, render_js=bool(body.get("render_js"))))


@csrf_exempt
@require_http_methods(["POST"])
def cluster_view(request, project_id: int):
    project = get_object_or_404(Project, pk=project_id)
    body = _load_body(request)
    keywords = body.get("keywords") or []
    if not isinstance(keywords, list) or not keywords:
        return JsonResponse({"error": "keywords (non-empty list) is required"},
                           status=400)
    kset = cluster_and_store(
        project,
        name=body.get("name", "Keyword set"),
        keywords=[str(k) for k in keywords],
        threshold=float(body.get("threshold", 0.35)),
    )
    return JsonResponse({
        "id": kset.id,
        "name": kset.name,
        "backend_used": kset.backend_used,
        "clusters": [
            {"label": c.label, "size": c.size, "keywords": c.keywords}
            for c in kset.clusters.all()
        ],
    }, status=201)


@csrf_exempt
@require_http_methods(["POST"])
def brief_view(request, project_id: int):
    project = get_object_or_404(Project, pk=project_id)
    body = _load_body(request)
    target = (body.get("target_keyword") or "").strip()
    if not target:
        return JsonResponse({"error": "target_keyword is required"}, status=400)
    brief = draft_and_store(
        project,
        target,
        related_keywords=body.get("related_keywords") or [],
        use_ollama=bool(body.get("use_ollama", False)),
    )
    return JsonResponse({"id": brief.id, **brief.payload}, status=201)
