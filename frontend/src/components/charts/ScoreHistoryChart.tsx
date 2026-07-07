// Dependency-free SVG line chart of average score over successive crawls.
// Implements the roadmap's "track score changes over time" / crawl-diffing item.

interface Point {
  label: string;
  score: number;
}

export default function ScoreHistoryChart({
  points,
  width = 560,
  height = 200,
}: {
  points: Point[];
  width?: number;
  height?: number;
}) {
  if (points.length === 0)
    return <p className="text-sm text-slate-400">No crawl history yet.</p>;

  const pad = { top: 16, right: 16, bottom: 28, left: 32 };
  const iw = width - pad.left - pad.right;
  const ih = height - pad.top - pad.bottom;
  const n = points.length;
  const x = (i: number) => pad.left + (n === 1 ? iw / 2 : (i / (n - 1)) * iw);
  const y = (s: number) => pad.top + ih - (s / 100) * ih;

  const line = points.map((p, i) => `${x(i)},${y(p.score)}`).join(" ");
  const area =
    `${pad.left},${pad.top + ih} ` +
    points.map((p, i) => `${x(i)},${y(p.score)}`).join(" ") +
    ` ${x(n - 1)},${pad.top + ih}`;

  return (
    <svg width="100%" viewBox={`0 0 ${width} ${height}`} role="img"
         aria-label="Average SEO score over time">
      {[0, 25, 50, 75, 100].map((g) => (
        <g key={g}>
          <line x1={pad.left} x2={pad.left + iw} y1={y(g)} y2={y(g)}
                stroke="#f1f5f9" />
          <text x={pad.left - 6} y={y(g)} textAnchor="end" dominantBaseline="central"
                fontSize="10" fill="#94a3b8">{g}</text>
        </g>
      ))}
      <polygon points={area} fill="#2563eb" opacity="0.08" />
      <polyline points={line} fill="none" stroke="#2563eb" strokeWidth="2"
                strokeLinejoin="round" />
      {points.map((p, i) => (
        <g key={i}>
          <circle cx={x(i)} cy={y(p.score)} r="3.5" fill="#2563eb">
            <title>{`${p.label}: ${p.score}`}</title>
          </circle>
          <text x={x(i)} y={height - 8} textAnchor="middle" fontSize="9"
                fill="#94a3b8">{p.label}</text>
        </g>
      ))}
    </svg>
  );
}
