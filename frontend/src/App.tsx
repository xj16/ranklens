import { useState } from "react";
import AuditPanel from "./components/AuditPanel";
import BriefPanel from "./components/BriefPanel";
import ClusterPanel from "./components/ClusterPanel";
import SitePanel from "./components/SitePanel";

type Tab = "audit" | "site" | "cluster" | "brief";

const TABS: { id: Tab; label: string; blurb: string }[] = [
  { id: "audit", label: "On-page Audit", blurb: "Score a page and surface fixes" },
  { id: "site", label: "Site Report", blurb: "Crawl, chart & graph a whole site" },
  { id: "cluster", label: "Keyword Clusters", blurb: "Group queries into a topic map" },
  { id: "brief", label: "Content Brief", blurb: "Draft a competitor-aware outline" },
];

export default function App() {
  const [tab, setTab] = useState<Tab>("audit");

  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <header className="mb-8">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-600 text-lg font-black text-white">
            RL
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">RankLens</h1>
            <p className="text-sm text-slate-500">
              Open-source SEO &amp; content intelligence — 100% offline, no API keys.
            </p>
          </div>
        </div>
      </header>

      <nav className="mb-6 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`rounded-xl border p-3 text-left transition-colors ${
              tab === t.id
                ? "border-brand-500 bg-white shadow-sm"
                : "border-slate-200 bg-slate-50 hover:bg-white"
            }`}
          >
            <div
              className={`text-sm font-semibold ${
                tab === t.id ? "text-brand-700" : "text-slate-700"
              }`}
            >
              {t.label}
            </div>
            <div className="text-xs text-slate-400">{t.blurb}</div>
          </button>
        ))}
      </nav>

      <main className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        {tab === "audit" && <AuditPanel />}
        {tab === "site" && <SitePanel />}
        {tab === "cluster" && <ClusterPanel />}
        {tab === "brief" && <BriefPanel />}
      </main>

      <footer className="mt-8 text-center text-xs text-slate-400">
        RankLens · MIT licensed · Django + FastAPI + React ·{" "}
        <a
          href="https://github.com/xj16/ranklens"
          className="text-brand-600 hover:underline"
        >
          github.com/xj16/ranklens
        </a>
      </footer>
    </div>
  );
}
