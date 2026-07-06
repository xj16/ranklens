import { useState } from "react";
import { api } from "../api";
import { draftBriefLocal } from "../lib/localBrief";
import type { ContentBrief } from "../types";

export default function BriefPanel() {
  const [keyword, setKeyword] = useState("home composting");
  const [related, setRelated] = useState("compost bin\ncomposting for beginners\nvermicomposting");
  const [useApi, setUseApi] = useState(false);
  const [brief, setBrief] = useState<ContentBrief | null>(null);
  const [copied, setCopied] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setError(null);
    setLoading(true);
    setCopied(false);
    const relatedList = related.split("\n").map((r) => r.trim()).filter(Boolean);
    try {
      setBrief(
        useApi
          ? await api.brief(keyword.trim(), relatedList)
          : draftBriefLocal(keyword.trim(), relatedList)
      );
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

  return (
    <div className="space-y-5">
      <p className="text-sm text-slate-500">
        Draft a structured content brief a writer can act on — title, meta,
        outline, key terms and questions. Fully offline; with the Python API and
        a local Ollama model running, the outline gets an LLM polish.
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
        <div className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{error}</div>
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
                Outline (~{brief.target_word_count} words)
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
