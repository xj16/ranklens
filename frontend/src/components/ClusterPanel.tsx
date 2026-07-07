import { useMemo, useState } from "react";
import { api } from "../api";
import {
  clusterKeywordsLocalFull,
  LINKAGES,
  type ClusterOutput,
} from "../lib/localCluster";
import type { KeywordCluster, Linkage } from "../types";
import ClusterMap from "./charts/ClusterMap";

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
  "border-pink-300 bg-pink-50",
  "border-lime-300 bg-lime-50",
];

function cohesionLabel(c?: number): string {
  if (c === undefined) return "";
  if (c >= 0.5) return "tight";
  if (c >= 0.25) return "loose";
  return "weak";
}

export default function ClusterPanel() {
  const [text, setText] = useState(SAMPLE);
  const [threshold, setThreshold] = useState(0.2);
  const [linkage, setLinkage] = useState<Linkage>("average");
  const [useApi, setUseApi] = useState(false);
  const [apiResult, setApiResult] = useState<{
    clusters: KeywordCluster[];
    backend: string;
    suggested?: number;
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const keywords = useMemo(
    () => text.split("\n").map((k) => k.trim()).filter(Boolean),
    [text]
  );

  // Local clustering is instant, so it re-runs live as the slider/linkage move.
  const local: ClusterOutput = useMemo(
    () => clusterKeywordsLocalFull(keywords, threshold, linkage),
    [keywords, threshold, linkage]
  );

  const clusters = useApi && apiResult ? apiResult.clusters : local.clusters;
  const backend = useApi && apiResult ? apiResult.backend : "browser-tfidf";
  const suggested = useApi && apiResult?.suggested ? apiResult.suggested : local.suggested;

  async function runApi() {
    setError(null);
    setLoading(true);
    try {
      const res = await api.cluster(keywords, threshold, linkage);
      setApiResult({
        clusters: res.clusters,
        backend: res.backend_used,
        suggested: res.suggested_threshold,
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setUseApi(false);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-5">
      <p className="text-sm text-slate-500">
        Paste one keyword per line. RankLens groups them into topics and draws a
        live cluster map — drag the similarity slider to re-cluster instantly.
        Offline it uses in-browser TF-IDF; the Python API can use local Hugging
        Face embeddings for sharper clusters.
      </p>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={8}
        className="w-full rounded-lg border border-slate-300 p-3 text-sm focus:border-brand-500 focus:outline-none"
      />

      <div className="flex flex-wrap items-center gap-4">
        <label className="flex items-center gap-2 text-sm text-slate-600">
          Similarity
          <input
            type="range"
            min={0.05}
            max={0.6}
            step={0.01}
            value={threshold}
            onChange={(e) => setThreshold(parseFloat(e.target.value))}
          />
          <span className="w-9 tabular-nums">{threshold.toFixed(2)}</span>
        </label>
        <button
          onClick={() => setThreshold(suggested)}
          className="rounded-md bg-slate-100 px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-200"
          title="Set the threshold suggested from the similarity distribution"
        >
          suggest ({suggested.toFixed(2)})
        </button>
        <label className="flex items-center gap-2 text-sm text-slate-600">
          Linkage
          <select
            value={linkage}
            onChange={(e) => setLinkage(e.target.value as Linkage)}
            className="rounded-md border border-slate-300 px-2 py-1 text-sm"
          >
            {LINKAGES.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input
            type="checkbox"
            checked={useApi}
            onChange={(e) => {
              setUseApi(e.target.checked);
              if (e.target.checked) runApi();
            }}
          />
          Use Python API (embeddings)
        </label>
        {useApi && (
          <button
            onClick={runApi}
            disabled={loading}
            className="rounded-lg bg-brand-600 px-3 py-1.5 text-sm font-semibold text-white disabled:opacity-50"
          >
            {loading ? "Clustering…" : "Re-run via API"}
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{error}</div>
      )}

      <div className="text-sm text-slate-500">
        {clusters.length} cluster(s) · linkage:{" "}
        <span className="font-mono">{linkage}</span> · backend:{" "}
        <span className="font-mono">{backend}</span>
      </div>

      {/* the flagship interactive map (always from the local layout so it stays
          live as the slider moves; the API path shares the same keyword set) */}
      {local.keywords.length > 0 && (
        <ClusterMap data={local} />
      )}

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
              <div className="flex items-center gap-1.5">
                {c.cohesion !== undefined && (
                  <span
                    className="rounded-full bg-white px-2 py-0.5 text-xs font-medium text-slate-500"
                    title={`cohesion ${c.cohesion.toFixed(2)} — mean intra-cluster similarity`}
                  >
                    {cohesionLabel(c.cohesion)} {c.cohesion.toFixed(2)}
                  </span>
                )}
                <span className="rounded-full bg-white px-2 py-0.5 text-xs font-medium text-slate-500">
                  {c.size}
                </span>
              </div>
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
  );
}
