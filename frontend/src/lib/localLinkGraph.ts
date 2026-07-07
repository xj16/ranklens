// Client-side internal-link graph analysis — a mirror of seo/linkgraph.py.
// Aggregates crawled pages (url + same-host links) into a directed graph and
// derives orphans, dead-ends, click depth (BFS from root) and PageRank, so the
// Site tab can visualise site structure entirely in the browser.

import type { LinkGraph, LinkNode } from "../types";

function norm(url: string): string {
  const u = (url || "").trim().split("#")[0];
  return u.replace(/\/$/, "") || u;
}

interface RawPage {
  url: string;
  links: string[];
  depth?: number;
}

function pagerank(
  urls: string[],
  out: Map<string, string[]>,
  damping = 0.85,
  iterations = 40
): Map<string, number> {
  const n = urls.length;
  const rank = new Map<string, number>();
  if (n === 0) return rank;
  urls.forEach((u) => rank.set(u, 1 / n));
  for (let it = 0; it < iterations; it++) {
    let danglingMass = 0;
    urls.forEach((u) => {
      if ((out.get(u) || []).length === 0) danglingMass += rank.get(u)!;
    });
    const next = new Map<string, number>();
    urls.forEach((u) =>
      next.set(u, (1 - damping) / n + (damping * danglingMass) / n)
    );
    urls.forEach((u) => {
      const targets = out.get(u) || [];
      if (!targets.length) return;
      const share = (damping * rank.get(u)!) / targets.length;
      targets.forEach((t) => next.set(t, next.get(t)! + share));
    });
    urls.forEach((u) => rank.set(u, next.get(u)!));
  }
  return rank;
}

export function buildLinkGraph(pages: RawPage[], root: string): LinkGraph {
  const rootN = norm(root);
  const urls: string[] = [];
  const seen = new Set<string>();
  const depthBy = new Map<string, number>();
  pages.forEach((p) => {
    const u = norm(p.url);
    if (!u || seen.has(u)) return;
    seen.add(u);
    urls.push(u);
    if (typeof p.depth === "number" && p.depth >= 0) depthBy.set(u, p.depth);
  });

  const urlSet = new Set(urls);
  const out = new Map<string, string[]>();
  urls.forEach((u) => out.set(u, []));
  const inbound = new Map<string, number>();
  urls.forEach((u) => inbound.set(u, 0));
  const edges: { from: string; to: string }[] = [];

  pages.forEach((p) => {
    const src = norm(p.url);
    if (!urlSet.has(src)) return;
    const targetsSeen = new Set<string>();
    (p.links || []).forEach((link) => {
      const tgt = norm(link);
      if (!urlSet.has(tgt) || tgt === src || targetsSeen.has(tgt)) return;
      targetsSeen.add(tgt);
      out.get(src)!.push(tgt);
      edges.push({ from: src, to: tgt });
      inbound.set(tgt, inbound.get(tgt)! + 1);
    });
  });

  // BFS click depth from root
  const depth = new Map<string, number>();
  urls.forEach((u) => depth.set(u, -1));
  if (urlSet.has(rootN)) {
    depth.set(rootN, 0);
    let frontier = [rootN];
    while (frontier.length) {
      const nxt: string[] = [];
      frontier.forEach((u) => {
        (out.get(u) || []).forEach((t) => {
          if (depth.get(t) === -1) {
            depth.set(t, depth.get(u)! + 1);
            nxt.push(t);
          }
        });
      });
      frontier = nxt;
    }
  }
  urls.forEach((u) => {
    if (depth.get(u) === -1 && depthBy.has(u)) depth.set(u, depthBy.get(u)!);
  });

  const ranks = pagerank(urls, out);

  const nodes: LinkNode[] = urls.map((u) => ({
    url: u,
    inbound: inbound.get(u)!,
    outbound: (out.get(u) || []).length,
    depth: depth.get(u)!,
    pagerank: Math.round((ranks.get(u) || 0) * 10000) / 10000,
    is_orphan: inbound.get(u)! === 0 && u !== rootN,
    is_dead_end: (out.get(u) || []).length === 0,
  }));
  nodes.sort((a, b) => b.pagerank - a.pagerank || a.url.localeCompare(b.url));

  return {
    root: rootN,
    node_count: nodes.length,
    edge_count: edges.length,
    orphan_count: nodes.filter((n) => n.is_orphan).length,
    dead_end_count: nodes.filter((n) => n.is_dead_end).length,
    max_depth: Math.max(0, ...nodes.filter((n) => n.depth >= 0).map((n) => n.depth)),
    nodes,
    edges,
  };
}
