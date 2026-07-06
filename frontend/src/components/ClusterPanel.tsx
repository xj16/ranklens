import { useState } from "react";
import { api } from "../api";
import { clusterKeywordsLocal } from "../lib/localCluster";
import type { KeywordCluster } from "../types";

const SAMPLE = `best running shoes
top running shoes for men
running shoes review
how to bake sourdough bread
sourdough bread recipe
sourdough starter guide
electric car charging stations
ev charging near me
keyword research tools
free keyword research`;

const PALETTE = [
  "border-brand-300 bg-brand-50",
  "border-emerald-300 bg-emerald-50",
  "border-amber-300 bg-amber-50",
  "border-rose-300 bg-rose-50",
  "border-violet-300 bg-violet-50",
  "border-cyan-300 bg-cyan-50",
];

export default function ClusterPanel() {
  const [text, setText] = useState(SAMPLE);
  const [threshold, setThreshold] = useState(0.2);
  const [useApi, setUseApi] = useState(false);
  const [clusters, setClusters] = useState<KeywordCluster[] | null>(null);
  const [backend, setBackend] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setError(null);
    setLoading(true);
    const keywords = text
      .split("\n")
      .map((k) => k.trim())
      .filter(Boolean);
    try {
      if (useApi) {
        const res = await api.cluster(keywords, threshold);
        setClusters(res.clusters);
        setBackend(res.backend_used);
      } else {
        setClusters(clusterKeywordsLocal(keywords, threshold));
        setBackend("browser-tfidf");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-5">
      <p className="text-sm text-slate-500">
        Paste one keyword per line. RankLens groups them into topics so you know
        how many distinct pages to build. Offline it uses in-browser TF-IDF; the
        Python API can use local Hugging Face embeddings for sharper clusters.
      </p>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={9}
        className="w-full rounded-lg border border-slate-300 p-3 text-sm focus:border-brand-500 focus:outline-none"
      />

      <div className="flex flex-wrap items-center gap-4">
        <label className="flex items-center gap-2 text-sm text-slate-600">
          Similarity
          <input
            type="range"
            min={0.05}
            max={0.6}
            step={0.05}
            value={threshold}
            onChange={(e) => setThreshold(parseFloat(e.target.value))}
          />
          <span className="w-8 tabular-nums">{threshold.toFixed(2)}</span>
        </label>
        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input
            type="checkbox"
            checked={useApi}
            onChange={(e) => setUseApi(e.target.checked)}
          />
          Use Python API (embeddings)
        </label>
        <button
          onClick={run}
          disabled={loading}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
        >
          {loading ? "Clustering…" : "Cluster keywords"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{error}</div>
      )}

      {clusters && (
        <div className="animate-fadein space-y-4">
          <div className="text-sm text-slate-500">
            {clusters.length} cluster(s) · backend:{" "}
            <span className="font-mono">{backend}</span>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            {clusters.map((c, i) => (
              <div
                key={c.label + i}
                className={`rounded-xl border p-4 ${PALETTE[i % PALETTE.length]}`}
              >
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-semibold capitalize text-slate-800">
                    {c.label}
                  </span>
                  <span className="rounded-full bg-white px-2 py-0.5 text-xs font-medium text-slate-500">
                    {c.size}
                  </span>
                </div>
                <ul className="space-y-1 text-sm text-slate-600">
                  {c.keywords.map((kw) => (
                    <li key={kw}>· {kw}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
