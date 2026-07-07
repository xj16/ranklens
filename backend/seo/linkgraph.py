"""Internal-link graph analysis.

Turns a crawl (a set of pages each carrying their same-host outbound links)
into a directed graph and derives SEO-meaningful structure from it:

* **orphan pages**   -- reachable in the crawl but with zero inbound internal
  links (search engines struggle to discover and rank them).
* **dead-end pages** -- pages with no outbound internal links (they leak crawl
  equity and trap users).
* **click depth**    -- BFS distance from the homepage; pages buried deep get
  crawled and ranked less often.
* **PageRank**       -- the classic iterative link-authority score, so you can
  see which internal pages your own linking structure favours.

Everything here is pure Python (no numpy required) and deterministic, so it
runs in the browser-parity port, in CI, and inside the static demo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urldefrag


def _norm(url: str) -> str:
    return urldefrag((url or "").strip()).url.rstrip("/") or (url or "").strip()


@dataclass
class LinkNode:
    """One page in the internal-link graph."""

    url: str
    inbound: int = 0
    outbound: int = 0
    depth: int = -1          # click depth from the root; -1 == unreachable
    pagerank: float = 0.0
    is_orphan: bool = False
    is_dead_end: bool = False

    def as_dict(self) -> dict:
        return {
            "url": self.url,
            "inbound": self.inbound,
            "outbound": self.outbound,
            "depth": self.depth,
            "pagerank": round(self.pagerank, 4),
            "is_orphan": self.is_orphan,
            "is_dead_end": self.is_dead_end,
        }


@dataclass
class LinkGraph:
    """Aggregated internal-link graph plus derived diagnostics."""

    root: str
    nodes: list[LinkNode] = field(default_factory=list)
    edges: list[tuple[str, str]] = field(default_factory=list)

    @property
    def orphans(self) -> list[LinkNode]:
        return [n for n in self.nodes if n.is_orphan]

    @property
    def dead_ends(self) -> list[LinkNode]:
        return [n for n in self.nodes if n.is_dead_end]

    @property
    def max_depth(self) -> int:
        depths = [n.depth for n in self.nodes if n.depth >= 0]
        return max(depths) if depths else 0

    def as_dict(self) -> dict:
        return {
            "root": self.root,
            "node_count": len(self.nodes),
            "edge_count": len(self.edges),
            "orphan_count": len(self.orphans),
            "dead_end_count": len(self.dead_ends),
            "max_depth": self.max_depth,
            "nodes": [n.as_dict() for n in self.nodes],
            "edges": [{"from": s, "to": t} for s, t in self.edges],
        }


def _pagerank(urls: list[str], out_edges: dict[str, list[str]],
             *, damping: float = 0.85, iterations: int = 40) -> dict[str, float]:
    """Classic iterative PageRank over the internal-link graph.

    Dangling nodes (no outbound links) redistribute their mass uniformly, which
    keeps the rank vector normalised and convergent.
    """

    n = len(urls)
    if n == 0:
        return {}
    rank = {u: 1.0 / n for u in urls}
    url_set = set(urls)
    # keep only in-graph targets
    out = {u: [t for t in out_edges.get(u, []) if t in url_set] for u in urls}

    for _ in range(iterations):
        dangling_mass = sum(rank[u] for u in urls if not out[u])
        new_rank = {u: (1.0 - damping) / n + damping * dangling_mass / n
                    for u in urls}
        for u in urls:
            targets = out[u]
            if not targets:
                continue
            share = damping * rank[u] / len(targets)
            for t in targets:
                new_rank[t] += share
        rank = new_rank
    return rank


def build_link_graph(pages: list[dict], root: str) -> LinkGraph:
    """Build a :class:`LinkGraph` from crawl pages.

    Each ``page`` dict needs ``url`` and ``links`` (a list of same-host URLs);
    ``depth`` is honoured when present. Only edges whose target is itself a
    crawled page are kept, so the graph reflects the crawlable site.
    """

    root_n = _norm(root)
    # canonical URL list (crawled pages only), de-duplicated, order-preserving
    urls: list[str] = []
    seen: set[str] = set()
    depth_by: dict[str, int] = {}
    for p in pages:
        u = _norm(p.get("url", ""))
        if not u or u in seen:
            continue
        seen.add(u)
        urls.append(u)
        d = p.get("depth")
        if isinstance(d, int) and d >= 0:
            depth_by[u] = d

    url_set = set(urls)
    out_edges: dict[str, list[str]] = {u: [] for u in urls}
    edges: list[tuple[str, str]] = []
    inbound: dict[str, int] = {u: 0 for u in urls}

    for p in pages:
        src = _norm(p.get("url", ""))
        if src not in url_set:
            continue
        targets_seen: set[str] = set()
        for link in p.get("links", []) or []:
            tgt = _norm(link)
            if tgt not in url_set or tgt == src or tgt in targets_seen:
                continue
            targets_seen.add(tgt)
            out_edges[src].append(tgt)
            edges.append((src, tgt))
            inbound[tgt] += 1

    # BFS click-depth from the root (falls back to crawl depth if root absent)
    depth = {u: -1 for u in urls}
    if root_n in url_set:
        depth[root_n] = 0
        frontier = [root_n]
        while frontier:
            nxt: list[str] = []
            for u in frontier:
                for t in out_edges[u]:
                    if depth[t] == -1:
                        depth[t] = depth[u] + 1
                        nxt.append(t)
            frontier = nxt
    # anything still unreachable falls back to the crawl-recorded depth
    for u in urls:
        if depth[u] == -1 and u in depth_by:
            depth[u] = depth_by[u]

    ranks = _pagerank(urls, out_edges)

    nodes: list[LinkNode] = []
    for u in urls:
        node = LinkNode(
            url=u,
            inbound=inbound[u],
            outbound=len(out_edges[u]),
            depth=depth[u],
            pagerank=ranks.get(u, 0.0),
            is_orphan=(inbound[u] == 0 and u != root_n),
            is_dead_end=(len(out_edges[u]) == 0),
        )
        nodes.append(node)

    nodes.sort(key=lambda n: (-n.pagerank, n.url))
    return LinkGraph(root=root_n, nodes=nodes, edges=edges)


def link_graph_issues(graph: LinkGraph) -> list[dict]:
    """Surface link-structure problems as audit-style issues (code/severity)."""

    issues: list[dict] = []
    for node in graph.orphans:
        issues.append({
            "code": "link.orphan",
            "severity": "warning",
            "message": f"Orphan page (no internal links point to it): {node.url}",
            "url": node.url,
        })
    for node in graph.dead_ends:
        issues.append({
            "code": "link.dead_end",
            "severity": "info",
            "message": f"Dead-end page (no outgoing internal links): {node.url}",
            "url": node.url,
        })
    deep = [n for n in graph.nodes if n.depth >= 4]
    for node in deep:
        issues.append({
            "code": "link.deep",
            "severity": "info",
            "message": f"Page is {node.depth} clicks from the homepage: {node.url}",
            "url": node.url,
        })
    return issues
