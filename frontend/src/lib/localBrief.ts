// Client-side content-brief drafting — a mirror of the Python heuristic drafter
// (seo/briefs.py). Now competitor-aware: pass audited competitor pages and the
// word-count target + key terms become data-driven instead of the 1200 default.
// The Python API adds an optional local-Ollama polish; this stays heuristic.

import type { ContentBrief, PageAudit } from "../types";

function titleCase(text: string): string {
  const small = new Set(["a", "an", "the", "and", "or", "of", "to", "in", "for", "on", "with", "vs"]);
  return text
    .split(/\s+/)
    .map((w, i) =>
      i !== 0 && small.has(w.toLowerCase())
        ? w.toLowerCase()
        : w.charAt(0).toUpperCase() + w.slice(1)
    )
    .join(" ");
}

const TERM_STOP = new Set([
  "the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "with",
  "is", "are", "how", "what", "why", "when", "your", "you", "this", "that",
  "from", "by", "as", "at", "it", "be", "can", "will", "best", "guide",
]);

function extractTerms(texts: string[], limit = 12): string[] {
  const freq = new Map<string, number>();
  texts.forEach((t) => {
    (t.toLowerCase().match(/[a-z][a-z'-]+/g) || []).forEach((m) => {
      if (m.length < 3 || TERM_STOP.has(m)) return;
      freq.set(m, (freq.get(m) || 0) + 1);
    });
  });
  return [...freq.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, limit)
    .map(([t]) => t);
}

function targetWordCount(competitors: PageAudit[]): number {
  const counts = competitors.map((c) => c.word_count).filter((w) => w > 0);
  if (!counts.length) return 1200;
  const avg = counts.reduce((a, b) => a + b, 0) / counts.length;
  return Math.max(600, Math.min(3000, Math.round((avg * 1.1) / 50) * 50));
}

export function draftBriefLocal(
  targetKeyword: string,
  relatedKeywords: string[] = [],
  competitors: PageAudit[] = []
): ContentBrief {
  const target = targetKeyword.trim();
  const related = relatedKeywords
    .map((r) => r.trim())
    .filter((r) => r && r.toLowerCase() !== target.toLowerCase());

  const outline = [
    `What is ${target}?`,
    `Why ${target} matters`,
    `How to get started with ${target}`,
    ...related.slice(0, 4).map(titleCase),
    `Common mistakes with ${target}`,
    "Frequently asked questions",
    "Conclusion & next steps",
  ].filter((h, i, arr) => arr.findIndex((x) => x.toLowerCase() === h.toLowerCase()) === i);

  const questions = [
    `What is ${target}?`,
    `How does ${target} work?`,
    `Is ${target} worth it?`,
    `What are the best alternatives for ${target}?`,
  ];

  // key terms: mine competitor titles/H2s + related keywords, else the target
  const termSources: string[] = [...related];
  competitors.forEach((c) => {
    if (c.title) termSources.push(c.title);
    termSources.push(...c.h2);
  });
  const keyTerms = termSources.length
    ? extractTerms(termSources)
    : extractTerms([target]);

  const wordCount = targetWordCount(competitors);

  let title = titleCase(`${target}: The Complete Guide`);
  if (title.length > 60) title = titleCase(target);
  let meta = `Everything you need to know about ${target}. Learn the essentials, best practices, and next steps in this guide.`;
  if (meta.length > 160) meta = meta.slice(0, 157).trimEnd() + "...";

  const markdown =
    `# Content Brief: ${target}\n\n` +
    `**Suggested title:** ${title}\n` +
    `**Meta description:** ${meta}\n` +
    `**Target word count:** ~${wordCount} words\n\n` +
    `## Suggested outline\n` +
    outline.map((h) => `- ${h}`).join("\n") +
    `\n\n## Questions to answer\n` +
    questions.map((q) => `- ${q}`).join("\n") +
    (keyTerms.length ? `\n\n## Key terms to include\n${keyTerms.join(", ")}` : "") +
    `\n\n_Generated offline by RankLens (browser heuristics)._`;

  return {
    target_keyword: target,
    title,
    meta_description: meta,
    outline,
    key_terms: keyTerms,
    related_keywords: related,
    target_word_count: wordCount,
    questions,
    generated_with: "browser-heuristics",
    markdown,
  };
}
