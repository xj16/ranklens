"""Service layer: bridges the pure ``seo`` engine to Django persistence.

Views (Django and FastAPI) call these functions; they contain no HTTP logic
so they are easy to unit-test and reuse.
"""

from __future__ import annotations

from django.utils import timezone

from seo.audit import audit_html, audit_page
from seo.briefs import draft_brief
from seo.clustering import cluster_keywords
from seo.crawler import crawl_site, normalize_url
from seo.linkgraph import build_link_graph, link_graph_issues

from .models import Brief, Cluster, Crawl, KeywordSet, PageResult, Project


def run_crawl(project: Project, *, max_pages: int = 15, max_depth: int = 2,
              render_js: bool = False) -> Crawl:
    """Crawl a project's site, audit every page, persist results + link graph.

    Besides the per-page on-page audit, this aggregates the internal-link
    structure into a :class:`~seo.linkgraph.LinkGraph` (orphans, dead-ends,
    click-depth, PageRank) stored on the crawl, and folds any link-structure
    problems into the relevant page's issue list.
    """

    crawl = Crawl.objects.create(project=project, status="running")
    try:
        root = normalize_url(project.root_url)
        session = crawl_site(
            root,
            max_pages=max_pages,
            max_depth=max_depth,
            render_js=render_js,
        )

        # Build the internal-link graph from the OK pages, then index
        # link-structure issues by URL so we can attach them per page.
        graph_pages = [
            {"url": p.url, "links": p.links, "depth": p.depth}
            for p in session.pages if p.ok
        ]
        graph = build_link_graph(graph_pages, root)
        issues_by_url: dict[str, list[dict]] = {}
        for issue in link_graph_issues(graph):
            issues_by_url.setdefault(issue["url"], []).append(
                {"code": issue["code"], "severity": issue["severity"],
                 "message": issue["message"]})

        for page in session.pages:
            if not page.ok:
                continue
            audit = audit_html(page.html, url=page.url)
            signals = audit.as_dict()
            issues = signals.pop("issues", [])
            issues.extend(issues_by_url.get(audit.url or page.url, []))
            PageResult.objects.create(
                crawl=crawl,
                url=audit.url or page.url,
                score=audit.score,
                title=audit.title or "",
                word_count=audit.word_count,
                issues=issues,
                signals=signals,
            )
        crawl.pages_crawled = crawl.pages.count()
        crawl.recompute_average()
        crawl.link_graph = graph.as_dict()
        crawl.status = "done"
    except Exception as exc:  # pragma: no cover - defensive
        crawl.status = "failed"
        crawl.average_score = None
        crawl._error = str(exc)  # type: ignore[attr-defined]
    finally:
        crawl.finished_at = timezone.now()
        crawl.save()
    return crawl


def audit_single_url(url: str, *, render_js: bool = False) -> dict:
    """Audit one URL without persisting. Used by the FastAPI quick-audit."""

    return audit_page(normalize_url(url), render_js=render_js).as_dict()


def cluster_and_store(project: Project, name: str, keywords: list[str],
                      *, threshold: float = 0.35) -> KeywordSet:
    """Cluster a keyword list and persist the KeywordSet + Cluster rows."""

    clusters, backend = cluster_keywords(keywords, threshold=threshold)
    kset = KeywordSet.objects.create(
        project=project, name=name, keywords=keywords, backend_used=backend)
    for c in clusters:
        Cluster.objects.create(
            keyword_set=kset, label=c.label, keywords=c.keywords, size=c.size)
    return kset


def draft_and_store(project: Project, target_keyword: str,
                    related_keywords: list[str] | None = None,
                    *, use_ollama: bool = False) -> Brief:
    """Draft a content brief and persist it."""

    brief = draft_brief(target_keyword, related_keywords=related_keywords,
                        use_ollama=use_ollama)
    return Brief.objects.create(
        project=project,
        target_keyword=target_keyword,
        payload=brief.as_dict(),
        generated_with=brief.generated_with,
    )
