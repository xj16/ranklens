// Dependency-free SVG heatmap: which issue codes hit which pages. Rows = pages,
// columns = issue codes, cell shaded by the issue's severity. Gives an at-a-
// glance view of where problems cluster across a whole-site crawl.

import type { CrawlPage } from "../../types";

const SEV_COLOR: Record<string, string> = {
  critical: "#e11d48",
  warning: "#f59e0b",
  info: "#38bdf8",
};

function pagePath(url: string): string {
  try {
    const p = new URL(url).pathname;
    return p.length > 22 ? "…" + p.slice(-21) : p || "/";
  } catch {
    return url.length > 22 ? "…" + url.slice(-21) : url;
  }
}

export default function IssueHeatmap({ pages }: { pages: CrawlPage[] }) {
  const rows = pages.filter((p) => !p.error).slice(0, 40);
  // rank issue codes by frequency, keep the worst offenders
  const freq = new Map<string, { count: number; severity: string }>();
  rows.forEach((p) =>
    (p.issues || []).forEach((i) => {
      const cur = freq.get(i.code) || { count: 0, severity: i.severity };
      cur.count += 1;
      freq.set(i.code, cur);
    })
  );
  const codes = [...freq.entries()]
    .sort((a, b) => b[1].count - a[1].count)
    .slice(0, 14)
    .map(([code, meta]) => ({ code, severity: meta.severity }));

  if (rows.length === 0 || codes.length === 0)
    return <p className="text-sm text-slate-400">No issues to map.</p>;

  const cell = 20;
  const labelW = 170;
  const headerH = 96;
  const width = labelW + codes.length * cell + 8;
  const height = headerH + rows.length * cell + 8;
  const byRow = rows.map((p) => new Set((p.issues || []).map((i) => i.code)));

  return (
    <div className="overflow-x-auto">
      <svg width={width} height={height} role="img"
           aria-label="Issue frequency heatmap by page">
        {/* column headers (rotated) */}
        {codes.map((c, ci) => (
          <text
            key={c.code}
            x={labelW + ci * cell + cell / 2}
            y={headerH - 6}
            fontSize="10"
            fill="#475569"
            transform={`rotate(-55 ${labelW + ci * cell + cell / 2} ${headerH - 6})`}
          >
            {c.code}
          </text>
        ))}
        {rows.map((p, ri) => (
          <g key={ri}>
            <text x={0} y={headerH + ri * cell + cell / 2 + 4} fontSize="10"
                  fill="#334155">
              {pagePath(p.url)}
            </text>
            {codes.map((c, ci) => {
              const hit = byRow[ri].has(c.code);
              return (
                <rect
                  key={c.code}
                  x={labelW + ci * cell + 1}
                  y={headerH + ri * cell + 1}
                  width={cell - 2}
                  height={cell - 2}
                  rx="2"
                  fill={hit ? SEV_COLOR[c.severity] || "#94a3b8" : "#f1f5f9"}
                  opacity={hit ? 0.9 : 1}
                >
                  {hit && <title>{`${pagePath(p.url)} — ${c.code}`}</title>}
                </rect>
              );
            })}
          </g>
        ))}
      </svg>
    </div>
  );
}
