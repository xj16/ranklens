"""RankLens SEO & content-intelligence engine.

A dependency-light, fully-offline toolkit that powers RankLens:

* ``crawler``       -- fetch pages (requests, with an optional Selenium fallback)
* ``audit``         -- on-page SEO scoring for a single page
* ``clustering``    -- group keywords with local embeddings (TF-IDF fallback)
* ``briefs``        -- draft content briefs offline from a keyword cluster
* ``adapters``      -- optional BYO-key connectors (Semrush / GA) with stubs

Everything here is pure-Python and import-safe: heavy optional dependencies
(``sentence-transformers``, ``selenium``) are imported lazily so the package
works — and the test-suite runs — with only the standard library plus a
handful of tiny wheels.
"""

from .audit import PageAudit, audit_html, audit_page
from .briefs import ContentBrief, draft_brief
from .clustering import KeywordCluster, cluster_keywords, suggest_threshold
from .crawler import (CrawlResult, SSRFError, crawl_site, fetch_page,
                      is_safe_public_url)
from .linkgraph import LinkGraph, build_link_graph, link_graph_issues

__all__ = [
    "PageAudit",
    "audit_html",
    "audit_page",
    "ContentBrief",
    "draft_brief",
    "KeywordCluster",
    "cluster_keywords",
    "suggest_threshold",
    "CrawlResult",
    "crawl_site",
    "fetch_page",
    "is_safe_public_url",
    "SSRFError",
    "LinkGraph",
    "build_link_graph",
    "link_graph_issues",
]

__version__ = "0.2.0"
