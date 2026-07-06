import { useState } from "react";
import { api } from "../api";
import { auditHtmlLocal } from "../lib/localAudit";
import type { PageAudit } from "../types";
import IssueList from "./IssueList";
import ScoreBadge from "./ScoreBadge";

const SAMPLE = `<!doctype html>
<html lang="en">
<head>
  <title>10 Tips</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
</head>
<body>
  <h1>10 Tips</h1>
  <h1>Bonus Tips</h1>
  <p>Short article without much content.</p>
  <img src="a.jpg">
</body>
</html>`;

function Signal({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-2">
      <div className="text-xs uppercase tracking-wide text-slate-400">{label}</div>
      <div className="truncate text-sm font-medium text-slate-700">{value}</div>
    </div>
  );
}

export default function AuditPanel() {
  const [mode, setMode] = useState<"url" | "html">("html");
  const [url, setUrl] = useState("");
  const [html, setHtml] = useState(SAMPLE);
  const [result, setResult] = useState<PageAudit | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setError(null);
    setLoading(true);
    try {
      if (mode === "html") {
        // Fully client-side — no backend required.
        setResult(auditHtmlLocal(html, url));
      } else {
        setResult(await api.auditUrl(url));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex gap-2">
        <button
          onClick={() => setMode("html")}
          className={`rounded-md px-3 py-1.5 text-sm font-medium ${mode === "html" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600"}`}
        >
          Paste HTML (offline)
        </button>
        <button
          onClick={() => setMode("url")}
          className={`rounded-md px-3 py-1.5 text-sm font-medium ${mode === "url" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600"}`}
        >
          Fetch URL (needs API)
        </button>
      </div>

      {mode === "url" ? (
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://example.com"
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
        />
      ) : (
        <textarea
          value={html}
          onChange={(e) => setHtml(e.target.value)}
          rows={10}
          spellCheck={false}
          className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs focus:border-brand-500 focus:outline-none"
        />
      )}

      <button
        onClick={run}
        disabled={loading}
        className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
      >
        {loading ? "Analyzing…" : "Run audit"}
      </button>

      {error && (
        <div className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {result && (
        <div className="animate-fadein space-y-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center gap-4">
            <ScoreBadge score={result.score} size="lg" />
            <div className="min-w-0">
              <div className="truncate text-lg font-semibold text-slate-800">
                {result.title || "(no title)"}
              </div>
              <div className="truncate text-sm text-slate-400">
                {result.url || "pasted HTML"}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <Signal label="Words" value={result.word_count} />
            <Signal label="H1 / H2" value={`${result.h1.length} / ${result.h2.length}`} />
            <Signal label="Images (no alt)" value={`${result.images_total} (${result.images_missing_alt})`} />
            <Signal label="Links int/ext" value={`${result.links_internal}/${result.links_external}`} />
            <Signal label="Viewport" value={result.has_viewport ? "yes" : "no"} />
            <Signal label="Canonical" value={result.canonical ? "yes" : "no"} />
            <Signal label="Open Graph" value={result.open_graph ? "yes" : "no"} />
            <Signal label="Schema.org" value={result.structured_data ? "yes" : "no"} />
          </div>

          <div>
            <h3 className="mb-2 text-sm font-semibold text-slate-700">
              Issues ({result.issues.length})
            </h3>
            <IssueList issues={result.issues} />
          </div>
        </div>
      )}
    </div>
  );
}
