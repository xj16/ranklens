// Dependency-free SVG histogram of per-page scores across a crawl.

const BUCKETS = [
  { label: "0-49", min: 0, max: 49, color: "#e11d48" },
  { label: "50-69", min: 50, max: 69, color: "#d97706" },
  { label: "70-84", min: 70, max: 84, color: "#f59e0b" },
  { label: "85-100", min: 85, max: 100, color: "#059669" },
];

export default function ScoreDistribution({
  scores,
  width = 340,
  height = 180,
}: {
  scores: number[];
  width?: number;
  height?: number;
}) {
  const counts = BUCKETS.map(
    (b) => scores.filter((s) => s >= b.min && s <= b.max).length
  );
  const maxCount = Math.max(1, ...counts);
  const pad = { top: 12, right: 12, bottom: 30, left: 24 };
  const iw = width - pad.left - pad.right;
  const ih = height - pad.top - pad.bottom;
  const bw = iw / BUCKETS.length;

  return (
    <svg width="100%" viewBox={`0 0 ${width} ${height}`} role="img"
         aria-label="Distribution of page scores">
      {BUCKETS.map((b, i) => {
        const h = (counts[i] / maxCount) * ih;
        const x = pad.left + i * bw + bw * 0.15;
        const w = bw * 0.7;
        const y = pad.top + ih - h;
        return (
          <g key={b.label}>
            <rect x={x} y={y} width={w} height={h} rx="3" fill={b.color}>
              <title>{`${counts[i]} page(s) scoring ${b.label}`}</title>
            </rect>
            {counts[i] > 0 && (
              <text x={x + w / 2} y={y - 4} textAnchor="middle" fontSize="11"
                    fontWeight="600" fill="#334155">{counts[i]}</text>
            )}
            <text x={x + w / 2} y={height - 14} textAnchor="middle" fontSize="10"
                  fill="#64748b">{b.label}</text>
          </g>
        );
      })}
    </svg>
  );
}
