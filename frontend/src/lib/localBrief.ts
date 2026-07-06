// Client-side content-brief drafting — a lighter mirror of the Python
// heuristic drafter so the Brief tab works offline. The Python API adds an
// optional local-Ollama polish step; this browser version stays heuristic.

import type { ContentBrief } from "../types";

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

export function draftBriefLocal(
  targetKeyword: string,
  relatedKeywords: string[] = []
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

  const keyTerms = Array.from(
    new Set(
      [target, ...related]
        .join(" ")
        .toLowerCase()
        .match(/[a-z][a-z'-]{2,}/g) || []
    )
  ).slice(0, 12);

  let title = titleCase(`${target}: The Complete Guide`);
  if (title.length > 60) title = titleCase(target);
  let meta = `Everything you need to know about ${target}. Learn the essentials, best practices, and next steps in this guide.`;
  if (meta.length > 160) meta = meta.slice(0, 157).trimEnd() + "...";

  const markdown =
    `# Content Brief: ${target}\n\n` +
    `**Suggested title:** ${title}\n` +
    `**Meta description:** ${meta}\n` +
    `**Target word count:** ~1200 words\n\n` +
    `## Suggested outline\n` +
    outline.map((h) => `- ${h}`).join("\n") +
    `\n\n## Questions to answer\n` +
    questions.map((q) => `- ${q}`).join("\n") +
    `\n\n_Generated offline by RankLens (browser heuristics)._`;

  return {
    target_keyword: target,
    title,
    meta_description: meta,
    outline,
    key_terms: keyTerms,
    related_keywords: related,
    target_word_count: 1200,
    questions,
    generated_with: "browser-heuristics",
    markdown,
  };
}
