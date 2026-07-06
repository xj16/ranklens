// Client-side TF-IDF keyword clustering — mirrors the Python builtin fallback
// so the Cluster tab works fully in-browser with no backend. For best quality
// (local sentence-transformers embeddings) run the Python API and it takes over.

import type { KeywordCluster } from "../types";

const STOP = new Set([
  "the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "with",
  "is", "are", "how", "what", "best", "vs", "your", "you",
]);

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

function labelFor(keywords: string[]): string {
  const freq = new Map<string, number>();
  keywords.forEach((kw) =>
    tokens(kw).forEach((t) => freq.set(t, (freq.get(t) || 0) + 1))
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
  return keywords.reduce((a, b) => (a.length <= b.length ? a : b));
}

export function clusterKeywordsLocal(
  raw: string[],
  threshold = 0.35
): KeywordCluster[] {
  const seen = new Set<string>();
  const keywords: string[] = [];
  raw.forEach((kw) => {
    const k = kw.trim();
    if (k && !seen.has(k.toLowerCase())) {
      seen.add(k.toLowerCase());
      keywords.push(k);
    }
  });
  if (keywords.length === 0) return [];
  if (keywords.length === 1)
    return [{ label: labelFor(keywords), keywords, size: 1 }];

  const vecs = tfidfVectors(keywords);
  const n = keywords.length;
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

  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      if (cosine(vecs[i], vecs[j]) >= threshold) union(i, j);
    }
  }

  const groups = new Map<number, number[]>();
  for (let i = 0; i < n; i++) {
    const r = find(i);
    if (!groups.has(r)) groups.set(r, []);
    groups.get(r)!.push(i);
  }

  const clusters: KeywordCluster[] = [];
  groups.forEach((idxs) => {
    const members = idxs.map((i) => keywords[i]).sort();
    clusters.push({ label: labelFor(members), keywords: members, size: members.length });
  });
  clusters.sort((a, b) => b.size - a.size || a.label.localeCompare(b.label));
  return clusters;
}
