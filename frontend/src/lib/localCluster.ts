// Client-side TF-IDF keyword clustering — a faithful mirror of the Python
// engine (seo/clustering.py). It supports the same three linkage strategies
// (single / average / complete), reports a cohesion score per cluster, and
// generates 1-3 word labels, so the in-browser Cluster tab matches the backend.
// For best quality (local sentence-transformers embeddings) run the Python API.

import type { KeywordCluster, Linkage } from "../types";

const STOP = new Set([
  "the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "with",
  "is", "are", "how", "what", "best", "vs", "your", "you",
]);

export const LINKAGES: Linkage[] = ["single", "average", "complete"];

function tokens(text: string): string[] {
  return (text.toLowerCase().match(/[a-z0-9]+/g) || []).filter(
    (t) => !STOP.has(t)
  );
}

function tfidfVectors(keywords: string[]): Map<string, number>[] {
  const docs = keywords.map(tokens);
  const n = docs.length;
  const df = new Map<string, number>();
  docs.forEach((doc) => {
    new Set(doc).forEach((t) => df.set(t, (df.get(t) || 0) + 1));
  });
  return docs.map((doc) => {
    const tf = new Map<string, number>();
    doc.forEach((t) => tf.set(t, (tf.get(t) || 0) + 1));
    const vec = new Map<string, number>();
    tf.forEach((count, term) => {
      const idf = Math.log((1 + n) / (1 + (df.get(term) || 0))) + 1;
      vec.set(term, (count / Math.max(doc.length, 1)) * idf);
    });
    let norm = 0;
    vec.forEach((v) => (norm += v * v));
    norm = Math.sqrt(norm) || 1;
    const out = new Map<string, number>();
    vec.forEach((v, t) => out.set(t, v / norm));
    return out;
  });
}

function cosine(a: Map<string, number>, b: Map<string, number>): number {
  const [small, large] = a.size <= b.size ? [a, b] : [b, a];
  let sum = 0;
  small.forEach((v, t) => (sum += v * (large.get(t) || 0)));
  return sum;
}

/** Full NxN cosine-similarity matrix (used by the cluster-map visualization). */
export function similarityMatrix(keywords: string[]): number[][] {
  const vecs = tfidfVectors(keywords);
  const n = vecs.length;
  const sim = Array.from({ length: n }, () => new Array(n).fill(0));
  for (let i = 0; i < n; i++) {
    sim[i][i] = 1;
    for (let j = i + 1; j < n; j++) {
      const s = cosine(vecs[i], vecs[j]);
      sim[i][j] = sim[j][i] = s;
    }
  }
  return sim;
}

/** Suggest a similarity cut from the off-diagonal distribution (mean + 1σ). */
export function suggestThreshold(sim: number[][]): number {
  const vals: number[] = [];
  for (let i = 0; i < sim.length; i++)
    for (let j = i + 1; j < sim.length; j++) vals.push(sim[i][j]);
  if (!vals.length) return 0.35;
  const mean = vals.reduce((a, b) => a + b, 0) / vals.length;
  const variance =
    vals.reduce((a, b) => a + (b - mean) ** 2, 0) / vals.length;
  const cut = mean + Math.sqrt(variance);
  return Math.max(0.1, Math.min(0.6, Math.round(cut * 1000) / 1000));
}

function labelFor(keywords: string[]): string {
  const tokenLists = keywords.map(tokens);
  // 1) most common shared bigram
  const bigramFreq = new Map<string, number>();
  tokenLists.forEach((toks) => {
    for (let i = 0; i < toks.length - 1; i++) {
      const bg = `${toks[i]} ${toks[i + 1]}`;
      bigramFreq.set(bg, (bigramFreq.get(bg) || 0) + 1);
    }
  });
  let topBg = "";
  let topBgCount = 0;
  bigramFreq.forEach((count, bg) => {
    if (count > topBgCount || (count === topBgCount && bg.length < topBg.length)) {
      topBgCount = count;
      topBg = bg;
    }
  });
  if (topBgCount >= 2) return topBg;

  // 2) most common significant token
  const freq = new Map<string, number>();
  tokenLists.forEach((toks) =>
    toks.forEach((t) => freq.set(t, (freq.get(t) || 0) + 1))
  );
  let bestTerm = "";
  let bestCount = 0;
  freq.forEach((count, term) => {
    if (count > bestCount || (count === bestCount && term.length < bestTerm.length)) {
      bestCount = count;
      bestTerm = term;
    }
  });
  if (bestCount > 1) return bestTerm;

  // 3) shortest keyword
  return keywords.reduce((a, b) => (a.length <= b.length ? a : b));
}

function cohesionOf(members: number[], sim: number[][]): number {
  if (members.length < 2) return 1;
  let sum = 0;
  let pairs = 0;
  for (let a = 0; a < members.length; a++)
    for (let b = a + 1; b < members.length; b++) {
      sum += sim[members[a]][members[b]];
      pairs++;
    }
  return pairs ? sum / pairs : 1;
}

function singleLink(sim: number[][], threshold: number): number[][] {
  const n = sim.length;
  const parent = Array.from({ length: n }, (_, i) => i);
  const find = (x: number): number => {
    while (parent[x] !== x) {
      parent[x] = parent[parent[x]];
      x = parent[x];
    }
    return x;
  };
  const union = (a: number, b: number) => {
    const ra = find(a);
    const rb = find(b);
    if (ra !== rb) parent[Math.max(ra, rb)] = Math.min(ra, rb);
  };
  for (let i = 0; i < n; i++)
    for (let j = i + 1; j < n; j++)
      if (sim[i][j] >= threshold) union(i, j);
  const groups = new Map<number, number[]>();
  for (let i = 0; i < n; i++) {
    const r = find(i);
    if (!groups.has(r)) groups.set(r, []);
    groups.get(r)!.push(i);
  }
  return [...groups.values()].map((g) => g.sort((a, b) => a - b));
}

function linkageScore(
  a: number[],
  b: number[],
  sim: number[][],
  linkage: Linkage
): number {
  if (linkage === "complete") {
    let m = Infinity;
    a.forEach((i) => b.forEach((j) => (m = Math.min(m, sim[i][j]))));
    return m;
  }
  let total = 0;
  a.forEach((i) => b.forEach((j) => (total += sim[i][j])));
  return total / (a.length * b.length);
}

function agglomerative(
  sim: number[][],
  threshold: number,
  linkage: Linkage
): number[][] {
  const n = sim.length;
  let clusters: number[][] = Array.from({ length: n }, (_, i) => [i]);
  while (clusters.length > 1) {
    let best = -1;
    let pair: [number, number] | null = null;
    for (let i = 0; i < clusters.length; i++)
      for (let j = i + 1; j < clusters.length; j++) {
        const s = linkageScore(clusters[i], clusters[j], sim, linkage);
        if (s > best) {
          best = s;
          pair = [i, j];
        }
      }
    if (!pair || best < threshold) break;
    const [i, j] = pair;
    clusters[i] = [...clusters[i], ...clusters[j]].sort((a, b) => a - b);
    clusters.splice(j, 1);
  }
  return clusters.sort((a, b) => a[0] - b[0]);
}

export interface ClusterOutput {
  clusters: KeywordCluster[];
  /** the deduped keyword list in matrix order */
  keywords: string[];
  /** index groups (parallel to keywords) for the map viz */
  groups: number[][];
  sim: number[][];
  suggested: number;
}

export function clusterKeywordsLocalFull(
  raw: string[],
  threshold = 0.35,
  linkage: Linkage = "average"
): ClusterOutput {
  const seen = new Set<string>();
  const keywords: string[] = [];
  raw.forEach((kw) => {
    const k = kw.trim();
    if (k && !seen.has(k.toLowerCase())) {
      seen.add(k.toLowerCase());
      keywords.push(k);
    }
  });
  if (keywords.length === 0)
    return { clusters: [], keywords: [], groups: [], sim: [], suggested: 0.35 };
  if (keywords.length === 1)
    return {
      clusters: [{ label: labelFor(keywords), keywords, size: 1, cohesion: 1 }],
      keywords,
      groups: [[0]],
      sim: [[1]],
      suggested: 0.35,
    };

  const sim = similarityMatrix(keywords);
  const groups =
    linkage === "single"
      ? singleLink(sim, threshold)
      : agglomerative(sim, threshold, linkage);

  const clusters: KeywordCluster[] = groups.map((g) => {
    const members = g.map((i) => keywords[i]).sort();
    return {
      label: labelFor(members),
      keywords: members,
      size: members.length,
      cohesion: Math.round(cohesionOf(g, sim) * 1000) / 1000,
    };
  });
  clusters.sort((a, b) => b.size - a.size || a.label.localeCompare(b.label));
  return { clusters, keywords, groups, sim, suggested: suggestThreshold(sim) };
}

/** Backwards-compatible thin wrapper returning just the clusters. */
export function clusterKeywordsLocal(
  raw: string[],
  threshold = 0.35,
  linkage: Linkage = "average"
): KeywordCluster[] {
  return clusterKeywordsLocalFull(raw, threshold, linkage).clusters;
}
