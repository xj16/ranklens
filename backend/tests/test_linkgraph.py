"""Internal-link graph tests: orphans, dead-ends, click-depth, PageRank."""

from __future__ import annotations

from seo.linkgraph import build_link_graph, link_graph_issues

PAGES = [
    {"url": "https://ex.com/", "depth": 0,
     "links": ["https://ex.com/a", "https://ex.com/b"]},
    {"url": "https://ex.com/a", "depth": 1, "links": ["https://ex.com/b"]},
    {"url": "https://ex.com/b", "depth": 1, "links": []},           # dead-end
    {"url": "https://ex.com/orphan", "depth": 2,
     "links": ["https://ex.com/a"]},                                 # orphan
]


def test_graph_counts_and_edges():
    g = build_link_graph(PAGES, "https://ex.com/")
    d = g.as_dict()
    assert d["node_count"] == 4
    # root->a, root->b, a->b, orphan->a  == 4 edges (targets must be crawled)
    assert d["edge_count"] == 4


def test_orphans_and_dead_ends():
    g = build_link_graph(PAGES, "https://ex.com/")
    assert [n.url for n in g.orphans] == ["https://ex.com/orphan"]
    assert [n.url for n in g.dead_ends] == ["https://ex.com/b"]


def test_click_depth_bfs_from_root():
    g = build_link_graph(PAGES, "https://ex.com/")
    depth = {n.url: n.depth for n in g.nodes}
    # URLs are canonicalised (trailing slash stripped)
    assert depth["https://ex.com"] == 0
    assert depth["https://ex.com/a"] == 1
    assert depth["https://ex.com/b"] == 1
    # orphan is not link-reachable from root -> falls back to crawl depth
    assert depth["https://ex.com/orphan"] == 2


def test_pagerank_normalised_and_ordered():
    g = build_link_graph(PAGES, "https://ex.com/")
    total = sum(n.pagerank for n in g.nodes)
    assert abs(total - 1.0) < 1e-6
    # /b has the most inbound links -> should hold the highest rank
    assert g.nodes[0].url == "https://ex.com/b"


def test_edges_to_uncrawled_pages_dropped():
    pages = [{"url": "https://ex.com/", "depth": 0,
              "links": ["https://ex.com/missing"]}]
    g = build_link_graph(pages, "https://ex.com/")
    assert g.as_dict()["edge_count"] == 0


def test_link_issues_generated():
    g = build_link_graph(PAGES, "https://ex.com/")
    codes = {i["code"] for i in link_graph_issues(g)}
    assert "link.orphan" in codes
    assert "link.dead_end" in codes


def test_empty_graph_is_safe():
    g = build_link_graph([], "https://ex.com/")
    assert g.as_dict()["node_count"] == 0
    assert link_graph_issues(g) == []
