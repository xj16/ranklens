// Thin API client for the RankLens FastAPI backend.
// In dev, Vite proxies "/api" -> the FastAPI service (see vite.config.ts).

import type {
  ClusterResponse,
  ContentBrief,
  CrawlResult,
  PageAudit,
} from "./types";

const BASE = import.meta.env.VITE_API_BASE ?? "/api";

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new Error(`Request failed (${res.status}): ${detail || res.statusText}`);
  }
  return (await res.json()) as T;
}

export const api = {
  auditUrl: (url: string, renderJs = false) =>
    post<PageAudit>("/audit/url", { url, render_js: renderJs }),

  auditHtml: (html: string, url = "") =>
    post<PageAudit>("/audit/html", { html, url }),

  crawl: (url: string, maxPages = 10, maxDepth = 2) =>
    post<CrawlResult>("/crawl", {
      url,
      max_pages: maxPages,
      max_depth: maxDepth,
    }),

  cluster: (keywords: string[], threshold = 0.35, linkage = "average") =>
    post<ClusterResponse>("/cluster", { keywords, threshold, linkage }),

  brief: (targetKeyword: string, relatedKeywords: string[] = []) =>
    post<ContentBrief>("/brief", {
      target_keyword: targetKeyword,
      related_keywords: relatedKeywords,
    }),
};
