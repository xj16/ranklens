interface Props {
  score: number;
  size?: "sm" | "lg";
}

function color(score: number): string {
  if (score >= 80) return "text-emerald-600 bg-emerald-50 ring-emerald-200";
  if (score >= 50) return "text-amber-600 bg-amber-50 ring-amber-200";
  return "text-rose-600 bg-rose-50 ring-rose-200";
}

export default function ScoreBadge({ score, size = "sm" }: Props) {
  const cls = color(score);
  const dims = size === "lg" ? "h-20 w-20 text-2xl" : "h-11 w-11 text-sm";
  return (
    <div
      className={`flex items-center justify-center rounded-full font-bold ring-2 ${cls} ${dims}`}
      title={`SEO score ${score}/100`}
    >
      {score}
    </div>
  );
}
