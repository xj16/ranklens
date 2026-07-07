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
  cohesion?: number;
}

export interface ClusterResponse {
  backend_used: string;
  cluster_count: number;
  clusters: KeywordCluster[];
  suggested_threshold?: number;
  linkage?: string;
}

export type Linkage = "single" | "average" | "complete";

export interface LinkNode {
  url: string;
  inbound: number;
  outbound: number;
  depth: number;
  pagerank: number;
  is_orphan: boolean;
  is_dead_end: boolean;
}

export interface LinkGraph {
  root: string;
  node_count: number;
  edge_count: number;
  orphan_count: number;
  dead_end_count: number;
  max_depth: number;
  nodes: LinkNode[];
  edges: { from: string; to: string }[];
}

export interface CrawlPage extends PageAudit {
  depth?: number;
}

export interface CrawlResult {
  start_url: string;
  pages_crawled: number;
  average_score: number | null;
  pages: CrawlPage[];
  link_graph?: LinkGraph;
  link_issues?: (Issue & { url: string })[];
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
