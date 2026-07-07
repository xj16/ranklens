import { useState } from "react";
import { api } from "../api";
import { draftBriefLocal } from "../lib/localBrief";
import type { ContentBrief } from "../types";

interface CompetitorInfo {
  url: string;
  word_count: number;
  title: string | null;
  h2: string[];
}

export default function BriefPanel() {
  const [keyword, setKeyword] = useState("home composting");
  const [related, setRelated] = useState(
    "compost bin\ncomposting for beginners\nvermicomposting"
  );
  const [competitors, setCompetitors] = useState("");
  const [useApi, setUseApi] = useState(false);
  const [brief, setBrief] = useState<ContentBrief | null>(null);
  const [analyzed, setAnalyzed] = useState<CompetitorInfo[]>([]);
  const [copied, setCopied] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const competitorUrls = competitors
    .split("\n")
    .map((c) => c.trim())
    .filter((c) => /^https?:\/\//i.test(c));

  async function run() {
    setError(null);
    setLoading(true);
    setCopied(false);
    setAnalyzed([]);
    const relatedList = related.split("\n").map((r) => r.trim()).filter(Boolean);
    try {
      if (useApi) {
        // The API audits competitor URLs server-side (word count, title, H2)
        // and feeds them into the brief so the target is data-driven.
        const res = (await api.brief(keyword.trim(), [
          ...relatedList,
          ...competitorUrls,
        ])) as ContentBrief & { competitors_analyzed?: CompetitorInfo[] };
        setBrief(res);
        setAnalyzed(res.competitors_analyzed || []);
      } else {
        if (competitorUrls.length) {
          setError(
            "Competitor URLs are fetched server-side — tick “Use Python API” to " +
              "audit them. Drafting an offline brief without competitor data."
          );
        }
        setBrief(draftBriefLocal(keyword.trim(), relatedList));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  function copyMarkdown() {
    if (!brief) return;
    navigator.clipboard.writeText(brief.markdown).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  }

  const spread =
    analyzed.length > 0
      ? {
          min: Math.min(...analyzed.map((c) => c.word_count)),
          max: Math.max(...analyzed.map((c) => c.word_count)),
        }
      : null;

  return (
    <div className="space-y-5">
      <p className="text-sm text-slate-500">
        Draft a structured content brief a writer can act on — title, meta,
        outline, key terms and questions. Add competitor URLs and RankLens
        audits them (via the Python API) to set a data-driven word-count target
        and mine shared H2s and key terms.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="mb-1 block text-sm font-medium text-slate-600">
            Target keyword
          </label>
          <input
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
          />
        </div>
        <div>
          <label className="mb-1 block text-sm font-medium text-slate-600">
            Related keywords (one per line)
          </label>
          <textarea
            value={related}
            onChange={(e) => setRelated(e.target.value)}
            rows={3}
            className="w-full rounded-lg border border-slate-300 p-2 text-sm focus:border-brand-500 focus:outline-none"
          />
        </div>
      </div>

      <div>
        <label className="mb-1 block text-sm font-medium text-slate-600">
          Competitor URLs (one per line, optional)
        </label>
        <textarea
          value={competitors}
          onChange={(e) => setCompetitors(e.target.value)}
          rows={2}
          placeholder={"https://competitor-one.com/guide\nhttps://competitor-two.com/article"}
          className="w-full rounded-lg border border-slate-300 p-2 text-sm focus:border-brand-500 focus:outline-none"
        />
      </div>

      <div className="flex items-center gap-4">
        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input
            type="checkbox"
            checked={useApi}
            onChange={(e) => setUseApi(e.target.checked)}
          />
          Use Python API
        </label>
        <button
          onClick={run}
          disabled={loading || !keyword.trim()}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
        >
          {loading ? "Drafting…" : "Draft brief"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-700">{error}</div>
      )}

      {analyzed.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
          <h3 className="mb-2 text-sm font-semibold text-slate-700">
            Competitor analysis ({analyzed.length})
          </h3>
          {spread && (
            <p className="mb-2 text-sm text-slate-500">
              Word-count spread:{" "}
              <span className="font-medium text-slate-700">
                {spread.min.toLocaleString()}–{spread.max.toLocaleString()}
              </span>{" "}
              words · target set to{" "}
              <span className="font-semibold text-brand-700">
                ~{brief?.target_word_count.toLocaleString()}
              </span>
            </p>
          )}
          <ul className="space-y-1 text-sm text-slate-600">
            {analyzed.map((c) => (
              <li key={c.url} className="flex justify-between gap-2">
                <span className="truncate font-mono text-xs">{c.url}</span>
                <span className="shrink-0 tabular-nums text-slate-500">
                  {c.word_count.toLocaleString()} words · {c.h2.length} H2s
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {brief && (
        <div className="animate-fadein space-y-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-start justify-between gap-4">
            <div>
              <div className="text-xs uppercase tracking-wide text-slate-400">
                Suggested title
              </div>
              <div className="text-lg font-semibold text-slate-800">
                {brief.title}
              </div>
            </div>
            <button
              onClick={copyMarkdown}
              className="shrink-0 rounded-md bg-slate-100 px-3 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-200"
            >
              {copied ? "Copied!" : "Copy Markdown"}
            </button>
          </div>

          <div>
            <div className="text-xs uppercase tracking-wide text-slate-400">
              Meta description
            </div>
            <p className="text-sm text-slate-600">{brief.meta_description}</p>
          </div>

          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <h3 className="mb-2 text-sm font-semibold text-slate-700">
                Outline (~{brief.target_word_count.toLocaleString()} words)
              </h3>
              <ol className="list-decimal space-y-1 pl-5 text-sm text-slate-600">
                {brief.outline.map((h) => (
                  <li key={h}>{h}</li>
                ))}
              </ol>
            </div>
            <div className="space-y-4">
              <div>
                <h3 className="mb-2 text-sm font-semibold text-slate-700">
                  Questions to answer
                </h3>
                <ul className="space-y-1 text-sm text-slate-600">
                  {brief.questions.map((q) => (
                    <li key={q}>· {q}</li>
                  ))}
                </ul>
              </div>
              <div>
                <h3 className="mb-2 text-sm font-semibold text-slate-700">
                  Key terms
                </h3>
                <div className="flex flex-wrap gap-1.5">
                  {brief.key_terms.map((t) => (
                    <span
                      key={t}
                      className="rounded-full bg-brand-50 px-2 py-0.5 text-xs text-brand-700"
                    >
                      {t}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
          <div className="text-right text-xs text-slate-400">
            generated with {brief.generated_with}
          </div>
        </div>
      )}
    </div>
  );
}
