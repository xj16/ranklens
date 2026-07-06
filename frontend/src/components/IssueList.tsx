import type { Issue } from "../types";

const SEVERITY_STYLE: Record<Issue["severity"], string> = {
  critical: "bg-rose-100 text-rose-700",
  warning: "bg-amber-100 text-amber-700",
  info: "bg-sky-100 text-sky-700",
};

export default function IssueList({ issues }: { issues: Issue[] }) {
  if (issues.length === 0) {
    return (
      <p className="text-sm text-emerald-600">
        No issues found — this page looks healthy.
      </p>
    );
  }
  const order = { critical: 0, warning: 1, info: 2 };
  const sorted = [...issues].sort(
    (a, b) => order[a.severity] - order[b.severity]
  );
  return (
    <ul className="space-y-2">
      {sorted.map((issue, i) => (
        <li key={`${issue.code}-${i}`} className="flex items-start gap-2">
          <span
            className={`mt-0.5 shrink-0 rounded px-1.5 py-0.5 text-xs font-medium uppercase ${SEVERITY_STYLE[issue.severity]}`}
          >
            {issue.severity}
          </span>
          <span className="text-sm text-slate-700">{issue.message}</span>
        </li>
      ))}
    </ul>
  );
}
