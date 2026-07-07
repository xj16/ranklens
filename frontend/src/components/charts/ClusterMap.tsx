// Interactive keyword-cluster map — the flagship visualization. Nodes are
// keywords, grouped and coloured by cluster; node size scales with how central
// a keyword is to its cluster (mean similarity to siblings). A deterministic
// packed-bubble layout (clusters on a ring, keywords packed inside each cluster
// disk) keeps it stable and dependency-free, so it runs in the static demo.

import { useMemo, useState } from "react";
import type { ClusterOutput } from "../../lib/localCluster";

const PALETTE = [
  "#2563eb", "#059669", "#d97706", "#e11d48",
  "#7c3aed", "#0891b2", "#db2777", "#65a30d",
  "#ea580c", "#4f46e5",
];

interface Node {
  x: number;
  y: number;
  r: number;
  keyword: string;
  cluster: number;
  color: string;
}

export default function ClusterMap({
  data,
  width = 620,
  height = 460,
}: {
  data: ClusterOutput;
  width?: number;
  height?: number;
}) {
  const [hover, setHover] = useState<string | null>(null);

  const { nodes, hulls } = useMemo(() => {
    const { keywords, groups, sim } = data;
    const cx = width / 2;
    const cy = height / 2;
    const nodes: Node[] = [];
    const hulls: { x: number; y: number; r: number; color: string }[] = [];
    const G = groups.length;
    // radius of the ring the cluster centres sit on
    const ring = Math.min(width, height) * 0.32;

    groups.forEach((group, gi) => {
      const color = PALETTE[gi % PALETTE.length];
      const angle = G === 1 ? 0 : (gi / G) * 2 * Math.PI - Math.PI / 2;
      const gcx = G === 1 ? cx : cx + ring * Math.cos(angle);
      const gcy = G === 1 ? cy : cy + ring * Math.sin(angle);
      // cluster disk radius grows with membership
      const clusterR = 26 + Math.sqrt(group.length) * 20;
      hulls.push({ x: gcx, y: gcy, r: clusterR + 10, color });

      group.forEach((idx, ki) => {
        // centrality: mean similarity to siblings -> larger, more central node
        let central = 0;
        if (group.length > 1) {
          group.forEach((other) => {
            if (other !== idx) central += sim[idx][other];
          });
          central /= group.length - 1;
        } else {
          central = 1;
        }
        const nodeR = 5 + central * 9;
        // pack keywords inside the cluster disk on a small spiral
        const a = (ki / Math.max(group.length, 1)) * 2 * Math.PI;
        const rr = group.length === 1 ? 0 : clusterR * 0.55 * (0.4 + (ki % 3) * 0.28);
        nodes.push({
          x: gcx + rr * Math.cos(a),
          y: gcy + rr * Math.sin(a),
          r: nodeR,
          keyword: keywords[idx],
          cluster: gi,
          color,
        });
      });
    });
    return { nodes, hulls };
  }, [data, width, height]);

  if (nodes.length === 0)
    return <p className="text-sm text-slate-400">No keywords to map.</p>;

  return (
    <svg width="100%" viewBox={`0 0 ${width} ${height}`}
         className="rounded-xl bg-slate-50" role="img"
         aria-label="Keyword cluster map">
      {hulls.map((h, i) => (
        <circle key={i} cx={h.x} cy={h.y} r={h.r} fill={h.color}
                opacity="0.07" stroke={h.color} strokeOpacity="0.25"
                strokeDasharray="4 4" />
      ))}
      {nodes.map((n, i) => {
        const active = hover === null || hover === n.keyword;
        return (
          <g key={i} opacity={active ? 1 : 0.25}
             onMouseEnter={() => setHover(n.keyword)}
             onMouseLeave={() => setHover(null)}
             style={{ cursor: "pointer" }}>
            <circle cx={n.x} cy={n.y} r={n.r} fill={n.color} fillOpacity="0.85"
                    stroke="white" strokeWidth="1.5" />
            {(hover === n.keyword || nodes.length <= 24) && (
              <text x={n.x} y={n.y - n.r - 3} textAnchor="middle" fontSize="10"
                    fill="#334155" fontWeight={hover === n.keyword ? 700 : 400}>
                {n.keyword}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}
