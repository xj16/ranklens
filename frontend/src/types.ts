// Shared types mirroring the FastAPI response shapes.

export interface Issue {
  code: string;
  severity: "critical" | "warning" | "info";
  message: string;
}

export interface PageAudit {
  url: string;
  title: string | null;
  meta_description: string | null;
  canonical: string | null;
  meta_robots: string | null;
  h1: string[];
  h2: string[];
  word_count: number;
  images_total: number;
  images_missing_alt: number;
  links_internal: number;
  links_external: number;
  has_viewport: boolean;
  lang: string | null;
  structured_data: boolean;
  open_graph: boolean;
  score: number;
  issues: Issue[];
  error?: string;
}

export interface CrawlResponse {
  start_url: string;
  pages_crawled: number;
  average_score: number | null;
  pages: PageAudit[];
}

export interface KeywordCluster {
  label: string;
  keywords: string[];
  size: number;
}

export interface ClusterResponse {
  backend_used: string;
  cluster_count: number;
  clusters: KeywordCluster[];
}

export interface ContentBrief {
  target_keyword: string;
  title: string;
  meta_description: string;
  outline: string[];
  key_terms: string[];
  related_keywords: string[];
  target_word_count: number;
  questions: string[];
  generated_with: string;
  markdown: string;
}
