"""Offline content-brief drafting.

Given a target keyword (and optionally a cluster of related keywords plus
competitor page audits), produce a structured content brief a writer can act
on: suggested title, meta description, H2 outline, target word count, key
terms to cover, and internal-linking hints. Everything is generated with
deterministic heuristics -- no LLM required -- but if a local Ollama model is
running it will be used to polish the outline (graceful fallback when absent).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

from .audit import PageAudit

_WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z'-]+")
_STOP = {
    "the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "with",
    "is", "are", "how", "what", "why", "when", "your", "you", "this", "that",
    "from", "by", "as", "at", "it", "be", "can", "will", "best", "guide",
}


@dataclass
class ContentBrief:
    """A drafted content brief."""

    target_keyword: str
    title: str = ""
    meta_description: str = ""
    outline: list[str] = field(default_factory=list)
    key_terms: list[str] = field(default_factory=list)
    related_keywords: list[str] = field(default_factory=list)
    target_word_count: int = 0
    questions: list[str] = field(default_factory=list)
    generated_with: str = "heuristics"  # or "ollama"

    def as_dict(self) -> dict:
        return {
            "target_keyword": self.target_keyword,
            "title": self.title,
            "meta_description": self.meta_description,
            "outline": self.outline,
            "key_terms": self.key_terms,
            "related_keywords": self.related_keywords,
            "target_word_count": self.target_word_count,
            "questions": self.questions,
            "generated_with": self.generated_with,
        }

    def to_markdown(self) -> str:
        lines = [f"# Content Brief: {self.target_keyword}", ""]
        lines.append(f"**Suggested title:** {self.title}")
        lines.append(f"**Meta description:** {self.meta_description}")
        lines.append(f"**Target word count:** ~{self.target_word_count} words")
        lines.append("")
        lines.append("## Suggested outline")
        for h in self.outline:
            lines.append(f"- {h}")
        if self.questions:
            lines.append("")
            lines.append("## Questions to answer")
            for q in self.questions:
                lines.append(f"- {q}")
        if self.key_terms:
            lines.append("")
            lines.append("## Key terms to include")
            lines.append(", ".join(self.key_terms))
        if self.related_keywords:
            lines.append("")
            lines.append("## Related keywords / secondary targets")
            for kw in self.related_keywords:
                lines.append(f"- {kw}")
        lines.append("")
        lines.append(f"_Generated offline by RankLens ({self.generated_with})._")
        return "\n".join(lines)


def _title_case(text: str) -> str:
    small = {"a", "an", "the", "and", "or", "of", "to", "in", "for", "on", "with", "vs"}
    words = text.split()
    out = []
    for i, w in enumerate(words):
        if i != 0 and w.lower() in small:
            out.append(w.lower())
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out)


def _extract_terms(texts: list[str], limit: int = 12) -> list[str]:
    freq: dict[str, int] = {}
    for text in texts:
        for m in _WORD_RE.findall(text.lower()):
            if len(m) < 3 or m in _STOP:
                continue
            freq[m] = freq.get(m, 0) + 1
    ranked = sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))
    return [t for t, _ in ranked[:limit]]


def _default_outline(keyword: str, related: list[str]) -> list[str]:
    kw = _title_case(keyword)
    outline = [
        f"What is {keyword}?",
        f"Why {keyword} matters",
        f"How to get started with {keyword}",
    ]
    # weave related keywords into dedicated sections
    for r in related[:4]:
        if r.lower() != keyword.lower():
            outline.append(_title_case(r))
    outline.append(f"Common mistakes with {keyword}")
    outline.append("Frequently asked questions")
    outline.append("Conclusion & next steps")
    # de-dupe preserving order
    seen, deduped = set(), []
    for h in outline:
        if h.lower() not in seen:
            seen.add(h.lower())
            deduped.append(h)
    return deduped


def _questions_for(keyword: str) -> list[str]:
    return [
        f"What is {keyword}?",
        f"How does {keyword} work?",
        f"Is {keyword} worth it?",
        f"What are the best alternatives for {keyword}?",
    ]


def _target_word_count(competitors: list[PageAudit]) -> int:
    counts = [c.word_count for c in competitors if c.word_count > 0]
    if not counts:
        return 1200
    avg = sum(counts) / len(counts)
    # aim ~10% above the competitor average, clamped to a sane range
    return max(600, min(3000, int(round(avg * 1.1 / 50) * 50)))


def _try_ollama_outline(keyword: str, related: list[str]) -> Optional[list[str]]:
    """Ask a local Ollama model for an outline. Returns None if unavailable."""

    try:
        import requests
    except Exception:
        return None
    prompt = (
        "You are an SEO content strategist. Produce a JSON array of 6-9 concise "
        f"H2 section headings for an article targeting the keyword '{keyword}'."
    )
    if related:
        prompt += " Related keywords: " + ", ".join(related[:8]) + "."
    prompt += ' Respond with ONLY a JSON array of strings.'
    try:
        resp = requests.post(
            "http://localhost:11434/api/generate",
            json={"model": "llama3", "prompt": prompt, "stream": False,
                  "options": {"temperature": 0.3}},
            timeout=20,
        )
        if resp.status_code != 200:
            return None
        text = resp.json().get("response", "")
        match = re.search(r"\[.*\]", text, re.DOTALL)
        if not match:
            return None
        headings = json.loads(match.group(0))
        headings = [str(h).strip() for h in headings if str(h).strip()]
        return headings or None
    except Exception:
        return None


def draft_brief(
    target_keyword: str,
    *,
    related_keywords: Optional[list[str]] = None,
    competitors: Optional[list[PageAudit]] = None,
    use_ollama: bool = False,
) -> ContentBrief:
    """Draft a content brief for ``target_keyword``.

    ``related_keywords`` typically comes from a keyword cluster;
    ``competitors`` are :class:`PageAudit` objects for currently-ranking pages,
    used to set a competitive word-count target and mine key terms.
    """

    target_keyword = target_keyword.strip()
    related = [r.strip() for r in (related_keywords or []) if r.strip()
               and r.strip().lower() != target_keyword.lower()]
    competitors = competitors or []

    generated_with = "heuristics"
    outline: Optional[list[str]] = None
    if use_ollama:
        outline = _try_ollama_outline(target_keyword, related)
        if outline:
            generated_with = "ollama"
    if not outline:
        outline = _default_outline(target_keyword, related)

    # key terms: from competitor titles/headings + related keywords
    term_sources: list[str] = list(related)
    for c in competitors:
        if c.title:
            term_sources.append(c.title)
        term_sources.extend(c.h2)
    key_terms = _extract_terms(term_sources) if term_sources else _extract_terms([target_keyword])

    title = _title_case(f"{target_keyword}: The Complete Guide")
    if len(title) > 60:
        title = _title_case(target_keyword)

    meta = (f"Everything you need to know about {target_keyword}. "
            f"Learn the essentials, best practices, and next steps in this guide.")
    if len(meta) > 160:
        meta = meta[:157].rstrip() + "..."

    return ContentBrief(
        target_keyword=target_keyword,
        title=title,
        meta_description=meta,
        outline=outline,
        key_terms=key_terms,
        related_keywords=related,
        target_word_count=_target_word_count(competitors),
        questions=_questions_for(target_keyword),
        generated_with=generated_with,
    )
