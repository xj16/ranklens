import { useMemo, useState } from "react";
import { api } from "../api";
import { demoCrawl, demoHistory } from "../lib/demoData";
import type { CrawlPage, CrawlResult, Issue } from "../types";
import IssueHeatmap from "./charts/IssueHeatmap";
import LinkGraphView from "./charts/LinkGraphView";
import ScoreDistribution from "./charts/ScoreDistribution";
import ScoreGauge from "./charts/ScoreGauge";
import ScoreHistoryChart from "./charts/ScoreHistoryChart";
import ScoreBadge from "./ScoreBadge";

type SortKey = "score" | "word_count" | "url";

function critCount(issues: Issue[]): number {
  return issues.filter((i) => i.severity === "critical").length;
}

function path(url: string): string {
  try {
    return new URL(url).pathname || "/";
  } catch {
    return url;
  }
}

export default function SitePanel() {
  const [crawl, setCrawl] = useState<CrawlResult | null>(() => demoCrawl());
  const [isDemo, setIsDemo] = useState(true);
  const [url, setUrl] = useState("");
  const [maxPages, setMaxPages] = useState(15);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sort, setSort] = useState<SortKey>("score");
  const [asc, setAsc] = useState(true);

  async function runCrawl() {
    if (!url.trim()) return;
    setError(null);
    setLoading(true);
    try {
      const res = await api.crawl(url.trim(), maxPages, 2);
      setCrawl(res);
      setIsDemo(false);
    } catch (e) {
      setError(
        (e instanceof Error ? e.message : String(e)) +
          " — the whole-site crawl needs the Python API running (it can't fetch cross-origin from the browser). Showing the demo dataset."
      );
      setCrawl(demoCrawl());
      setIsDemo(true);
    } finally {
      setLoading(false);
    }
  }

  const okPages = useMemo<CrawlPage[]>(
    () => (crawl?.pages || []).filter((p) => !p.error),
    [crawl]
  );

  const sortedPages = useMemo(() => {
    const rows = [...okPages];
    rows.sort((a, b) => {
      let d = 0;
      if (sort === "score") d = a.score - b.score;
      else if (sort === "word_count") d = a.word_count - b.word_count;
      else d = path(a.url).localeCompare(path(b.url));
      return asc ? d : -d;
    });
    return rows;
  }, [okPages, sort, asc]);

  const history = useMemo(
    () => (crawl?.average_score != null ? demoHistory(crawl.average_score) : []),
    [crawl]
  );

  function toggleSort(key: SortKey) {
    if (sort === key) setAsc(!asc);
    else {
      setSort(key);
      setAsc(key === "url");
    }
  }

  const graph = crawl?.link_graph;

  return (
    <div className="space-y-6">
      <p className="text-sm text-slate-500">
        Crawl a whole site and see it as data: score distribution, an
        issue-frequency heatmap, the internal-link graph (with orphan &amp;
        dead-end detection), and score-over-time. Enter a URL to drive the live
        Python <code className="rounded bg-slate-100 px-1">/crawl</code> API, or
        explore the bundled demo site below.
      </p>

      <div className="flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-[220px]">
          <label className="mb-1 block text-xs font-medium text-slate-500">
            Site URL (needs the API)
          </label>
          <input
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://example.com"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
          />
        </div>
        <label className="text-xs text-slate-500">
          Max pages
          <input
            type="number"
            min={1}
            max={100}
            value={maxPages}
            onChange={(e) => setMaxPages(parseInt(e.target.value) || 15)}
            className="ml-2 w-16 rounded-lg border border-slate-300 px-2 py-2 text-sm"
          />
        </label>
        <button
          onClick={runCrawl}
          disabled={loading || !url.trim()}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
        >
          {loading ? "Crawling…" : "Crawl site"}
        </button>
        <button
          onClick={() => {
            setCrawl(demoCrawl());
            setIsDemo(true);
            setError(null);
          }}
          className="rounded-lg bg-slate-100 px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-200"
        >
          Load demo site
        </button>
      </div>

      {error && (
        <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-700">
          {error}
        </div>
      )}

      {crawl && (
        <div className="animate-fadein space-y-6">
          {isDemo && (
            <div className="rounded-lg bg-brand-50 px-3 py-2 text-xs text-brand-700">
              Showing bundled demo data for{" "}
              <span className="font-mono">{crawl.start_url}</span> · fully
              offline.
            </div>
          )}

          {/* summary strip */}
          <div className="grid gap-4 sm:grid-cols-[auto,1fr] sm:items-center">
            <div className="flex items-center justify-center rounded-xl border border-slate-200 p-4">
              <ScoreGauge
                score={Math.round(crawl.average_score ?? 0)}
                label="avg score"
              />
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Stat label="Pages" value={crawl.pages_crawled} />
              <Stat
                label="Orphans"
                value={graph?.orphan_count ?? 0}
                tone={graph && graph.orphan_count > 0 ? "warn" : "ok"}
              />
              <Stat
                label="Dead-ends"
                value={graph?.dead_end_count ?? 0}
                tone={graph && graph.dead_end_count > 0 ? "warn" : "ok"}
              />
              <Stat label="Max depth" value={graph?.max_depth ?? 0} />
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Score distribution">
              <ScoreDistribution scores={okPages.map((p) => p.score)} />
            </Card>
            <Card title="Average score over time" subtitle="(illustrative history)">
              <ScoreHistoryChart points={history} />
            </Card>
          </div>

          <Card title="Internal-link graph"
                subtitle="node size = PageRank · red = orphan · amber = dead-end">
            {graph && <LinkGraphView graph={graph} />}
          </Card>

          <Card title="Issue heatmap" subtitle="which issues hit which pages">
            <IssueHeatmap pages={okPages} />
          </Card>

          {/* sortable page table */}
          <Card title="Pages">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-400">
                    <Th active={sort === "url"} asc={asc} onClick={() => toggleSort("url")}>
                      URL
                    </Th>
                    <Th active={sort === "score"} asc={asc} onClick={() => toggleSort("score")}>
                      Score
                    </Th>
                    <Th active={sort === "word_count"} asc={asc} onClick={() => toggleSort("word_count")}>
                      Words
                    </Th>
                    <th className="py-2 pr-3">Critical</th>
                    <th className="py-2">Issues</th>
                  </tr>
                </thead>
                <tbody>
                  {sortedPages.map((p) => (
                    <tr key={p.url} className="border-b border-slate-100">
                      <td className="max-w-[240px] truncate py-2 pr-3 font-mono text-xs text-slate-600" title={p.url}>
                        {path(p.url)}
                      </td>
                      <td className="py-2 pr-3">
                        <ScoreBadge score={p.score} />
                      </td>
                      <td className="py-2 pr-3 tabular-nums text-slate-600">{p.word_count}</td>
                      <td className="py-2 pr-3">
                        {critCount(p.issues) > 0 ? (
                          <span className="rounded bg-rose-100 px-1.5 py-0.5 text-xs font-medium text-rose-700">
                            {critCount(p.issues)}
                          </span>
                        ) : (
                          <span className="text-slate-300">—</span>
                        )}
                      </td>
                      <td className="py-2 tabular-nums text-slate-500">{p.issues.length}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

function Card({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-3">
        <h3 className="text-sm font-semibold text-slate-700">{title}</h3>
        {subtitle && <p className="text-xs text-slate-400">{subtitle}</p>}
      </div>
      {children}
    </div>
  );
}

function Stat({
  label,
  value,
  tone = "neutral",
}: {
  label: string;
  value: number | string;
  tone?: "neutral" | "ok" | "warn";
}) {
  const c =
    tone === "warn"
      ? "text-rose-600"
      : tone === "ok"
        ? "text-emerald-600"
        : "text-slate-800";
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-2">
      <div className="text-xs uppercase tracking-wide text-slate-400">{label}</div>
      <div className={`text-xl font-bold tabular-nums ${c}`}>{value}</div>
    </div>
  );
}

function Th({
  children,
  active,
  asc,
  onClick,
}: {
  children: React.ReactNode;
  active: boolean;
  asc: boolean;
  onClick: () => void;
}) {
  return (
    <th
      onClick={onClick}
      className="cursor-pointer select-none py-2 pr-3 hover:text-slate-600"
    >
      {children}
      {active && <span className="ml-1">{asc ? "▲" : "▼"}</span>}
    </th>
  );
}
