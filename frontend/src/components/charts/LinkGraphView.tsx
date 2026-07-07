// Dependency-free internal-link graph diagram. Nodes are placed on concentric
// rings by click-depth from the homepage, sized by PageRank, and coloured to
// flag orphans (no inbound links) and dead-ends (no outbound links). Edges are
// the internal links between crawled pages.

import { useMemo, useState } from "react";
import type { LinkGraph } from "../../types";

function shortPath(url: string): string {
  try {
    const p = new URL(url).pathname || "/";
    return p.length > 26 ? "…" + p.slice(-25) : p;
  } catch {
    return url;
  }
}

export default function LinkGraphView({
  graph,
  width = 620,
  height = 460,
}: {
  graph: LinkGraph;
  width?: number;
  height?: number;
}) {
  const [hover, setHover] = useState<string | null>(null);

  const { pos, maxRank } = useMemo(() => {
    const cx = width / 2;
    const cy = height / 2;
    const maxDepth = Math.max(1, graph.max_depth);
    const rings = maxDepth + 1;
    const ringGap = Math.min(width, height) * 0.42 / rings;
    // group nodes by depth (unreachable => outermost ring)
    const byDepth = new Map<number, typeof graph.nodes>();
    graph.nodes.forEach((n) => {
      const d = n.depth < 0 ? maxDepth : n.depth;
      if (!byDepth.has(d)) byDepth.set(d, []);
      byDepth.get(d)!.push(n);
    });
    const pos = new Map<string, { x: number; y: number }>();
    byDepth.forEach((list, d) => {
      const radius = d * ringGap;
      list.forEach((n, i) => {
        if (d === 0 && list.length === 1) {
          pos.set(n.url, { x: cx, y: cy });
        } else {
          const a = (i / list.length) * 2 * Math.PI - Math.PI / 2;
          pos.set(n.url, {
            x: cx + radius * Math.cos(a),
            y: cy + radius * Math.sin(a),
          });
        }
      });
    });
    const maxRank = Math.max(0.0001, ...graph.nodes.map((n) => n.pagerank));
    return { pos, maxRank };
  }, [graph, width, height]);

  if (graph.nodes.length === 0)
    return <p className="text-sm text-slate-400">No pages to graph.</p>;

  function nodeColor(n: LinkGraph["nodes"][number]): string {
    if (n.is_orphan) return "#e11d48"; // orphan -> red
    if (n.is_dead_end) return "#d97706"; // dead-end -> amber
    return "#2563eb";
  }

  return (
    <svg width="100%" viewBox={`0 0 ${width} ${height}`}
         className="rounded-xl bg-slate-50" role="img"
         aria-label="Internal link graph">
      {graph.edges.map((e, i) => {
        const a = pos.get(e.from);
        const b = pos.get(e.to);
        if (!a || !b) return null;
        const active = hover === null || hover === e.from || hover === e.to;
        return (
          <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                stroke="#94a3b8" strokeWidth="1"
                opacity={active ? 0.35 : 0.08} />
        );
      })}
      {graph.nodes.map((n) => {
        const p = pos.get(n.url)!;
        const r = 5 + (n.pagerank / maxRank) * 14;
        const active = hover === null || hover === n.url;
        return (
          <g key={n.url} opacity={active ? 1 : 0.3}
             onMouseEnter={() => setHover(n.url)}
             onMouseLeave={() => setHover(null)}
             style={{ cursor: "pointer" }}>
            <circle cx={p.x} cy={p.y} r={r} fill={nodeColor(n)}
                    fillOpacity="0.85" stroke="white" strokeWidth="1.5">
              <title>{`${shortPath(n.url)}\nPageRank ${n.pagerank}\nin ${n.inbound} / out ${n.outbound} · depth ${n.depth}`}</title>
            </circle>
            {hover === n.url && (
              <text x={p.x} y={p.y - r - 4} textAnchor="middle" fontSize="10"
                    fontWeight="700" fill="#334155">{shortPath(n.url)}</text>
            )}
          </g>
        );
      })}
    </svg>
  );
}
