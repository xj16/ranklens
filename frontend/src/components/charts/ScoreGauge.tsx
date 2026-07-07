// Dependency-free SVG score ring (0-100). No chart library — just an arc.

interface Props {
  score: number;
  size?: number;
  label?: string;
}

function color(score: number): string {
  if (score >= 80) return "#059669"; // emerald-600
  if (score >= 50) return "#d97706"; // amber-600
  return "#e11d48"; // rose-600
}

export default function ScoreGauge({ score, size = 120, label }: Props) {
  const clamped = Math.max(0, Math.min(100, score));
  const stroke = size * 0.1;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const dash = (clamped / 100) * c;
  const cx = size / 2;
  return (
    <div className="flex flex-col items-center">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img"
           aria-label={`SEO score ${clamped} out of 100`}>
        <circle cx={cx} cy={cx} r={r} fill="none" stroke="#e2e8f0"
                strokeWidth={stroke} />
        <circle
          cx={cx}
          cy={cx}
          r={r}
          fill="none"
          stroke={color(clamped)}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${dash} ${c - dash}`}
          transform={`rotate(-90 ${cx} ${cx})`}
          style={{ transition: "stroke-dasharray 0.6s ease" }}
        />
        <text x={cx} y={cx} textAnchor="middle" dominantBaseline="central"
              fontSize={size * 0.28} fontWeight="700" fill={color(clamped)}>
          {clamped}
        </text>
      </svg>
      {label && <div className="mt-1 text-xs text-slate-500">{label}</div>}
    </div>
  );
}
