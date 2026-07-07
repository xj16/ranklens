// A client-side mirror of the Python on-page auditor. This lets the "Paste
// HTML" tab work entirely in-browser (no backend needed) using the DOM parser,
// which keeps the dashboard useful even on a static GitHub Pages deploy. The
// authoritative engine is the Python one; this is a faithful, lighter port.

import type { Issue, PageAudit } from "../types";

const TITLE_MIN = 30;
const TITLE_MAX = 60;
const META_MIN = 70;
const META_MAX = 160;
const MIN_WORDS = 300;
const WEIGHTS: Record<Issue["severity"], number> = {
  critical: 25,
  warning: 10,
  info: 3,
};

function wordCount(text: string): number {
  // Mirror the Python auditor's regex (\b\w[\w'-]*\b): a word starts with an
  // alphanumeric/underscore, then may contain word chars, apostrophes, hyphens.
  const matches = text.match(/\b\w[\w'-]*\b/g);
  return matches ? matches.length : 0;
}

// The Python parser (audit.py) inserts a space whenever a block-level tag
// opens, so text in adjacent blocks never fuses into one token. jsdom's
// textContent concatenates without separators, so we replicate that spacing by
// injecting a space before every block element's text — otherwise e.g.
// "…OK</title></head><body><h1>x" would count "OKx" as a single word.
const BLOCK_TAGS =
  "p,div,li,h1,h2,h3,h4,h5,h6,article,section,br";

function visibleText(doc: Document): string {
  doc.querySelectorAll(BLOCK_TAGS).forEach((el) => {
    el.insertBefore(doc.createTextNode(" "), el.firstChild);
  });
  return doc.documentElement.textContent || "";
}

export function auditHtmlLocal(html: string, url = ""): PageAudit {
  const doc = new DOMParser().parseFromString(html, "text/html");

  const title = doc.querySelector("title")?.textContent?.trim() || null;
  const metaDesc =
    doc
      .querySelector('meta[name="description" i]')
      ?.getAttribute("content")
      ?.trim() || null;
  const canonical =
    doc.querySelector('link[rel="canonical" i]')?.getAttribute("href")?.trim() ||
    null;
  const metaRobots =
    doc.querySelector('meta[name="robots" i]')?.getAttribute("content")?.trim() ||
    null;
  const hasViewport = !!doc.querySelector('meta[name="viewport" i]');
  const lang = doc.documentElement.getAttribute("lang") || null;
  const openGraph = !!doc.querySelector('meta[property^="og:" i]');
  const structuredData = !!doc.querySelector(
    'script[type="application/ld+json"]'
  );

  const h1 = Array.from(doc.querySelectorAll("h1"))
    .map((e) => e.textContent?.trim() || "")
    .filter(Boolean);
  const h2 = Array.from(doc.querySelectorAll("h2"))
    .map((e) => e.textContent?.trim() || "")
    .filter(Boolean);

  const imgs = Array.from(doc.querySelectorAll("img"));
  const imagesMissingAlt = imgs.filter(
    (i) => !(i.getAttribute("alt") || "").trim()
  ).length;

  let linksInternal = 0;
  let linksExternal = 0;
  const baseHost = (() => {
    try {
      return url ? new URL(url).host : "";
    } catch {
      return "";
    }
  })();
  Array.from(doc.querySelectorAll("a[href]")).forEach((a) => {
    const href = (a.getAttribute("href") || "").trim();
    if (!href || /^(#|mailto:|tel:|javascript:)/i.test(href)) return;
    if (/^https?:\/\//i.test(href)) {
      let host = "";
      try {
        host = new URL(href).host;
      } catch {
        /* ignore */
      }
      if (baseHost && host === baseHost) linksInternal += 1;
      else linksExternal += 1;
    } else {
      linksInternal += 1;
    }
  });

  // Word count over all visible text. The Python parser (audit.py) skips only
  // script/style/noscript/template and counts every other text node — which
  // includes the <title> in <head> — so we mirror that by counting the whole
  // document's text after stripping those tags and adding block-boundary spaces.
  doc.querySelectorAll("script,style,noscript,template").forEach((n) => n.remove());
  const words = wordCount(visibleText(doc));

  const issues: Issue[] = [];
  if (!title) issues.push({ code: "title.missing", severity: "critical", message: "Page has no <title> tag." });
  else if (title.length < TITLE_MIN)
    issues.push({ code: "title.short", severity: "warning", message: `Title is short (${title.length} chars); aim for ${TITLE_MIN}-${TITLE_MAX}.` });
  else if (title.length > TITLE_MAX)
    issues.push({ code: "title.long", severity: "warning", message: `Title is long (${title.length} chars); aim for ${TITLE_MIN}-${TITLE_MAX}.` });

  if (!metaDesc) issues.push({ code: "meta.missing", severity: "warning", message: "Missing meta description." });
  else if (metaDesc.length < META_MIN)
    issues.push({ code: "meta.short", severity: "info", message: `Meta description is short (${metaDesc.length} chars); aim for ${META_MIN}-${META_MAX}.` });
  else if (metaDesc.length > META_MAX)
    issues.push({ code: "meta.long", severity: "info", message: `Meta description is long (${metaDesc.length} chars); aim for ${META_MIN}-${META_MAX}.` });

  if (h1.length === 0) issues.push({ code: "h1.missing", severity: "critical", message: "Page has no <h1> heading." });
  else if (h1.length > 1) issues.push({ code: "h1.multiple", severity: "warning", message: `Page has ${h1.length} <h1> tags; use exactly one.` });
  if (h2.length === 0 && words > MIN_WORDS)
    issues.push({ code: "h2.missing", severity: "info", message: "Long page has no <h2> subheadings to structure content." });

  if (words < MIN_WORDS)
    issues.push({ code: "content.thin", severity: "warning", message: `Thin content (${words} words); aim for ${MIN_WORDS}+.` });

  if (imagesMissingAlt > 0)
    issues.push({
      code: "img.alt",
      severity: imagesMissingAlt > 2 ? "warning" : "info",
      message: `${imagesMissingAlt} image(s) missing alt text.`,
    });

  if (!hasViewport) issues.push({ code: "viewport.missing", severity: "warning", message: "No responsive viewport meta tag (mobile-unfriendly)." });
  if (!canonical) issues.push({ code: "canonical.missing", severity: "info", message: "No canonical link element." });
  if (!lang) issues.push({ code: "lang.missing", severity: "info", message: "No lang attribute on <html>." });
  if (!openGraph) issues.push({ code: "og.missing", severity: "info", message: "No Open Graph tags for rich social sharing." });
  if (metaRobots && metaRobots.toLowerCase().includes("noindex"))
    issues.push({ code: "robots.noindex", severity: "critical", message: "Page is set to noindex and will be excluded from search." });

  const penalty = issues.reduce((sum, i) => sum + WEIGHTS[i.severity], 0);
  const score = Math.max(0, 100 - penalty);

  return {
    url,
    title,
    meta_description: metaDesc,
    canonical,
    meta_robots: metaRobots,
    h1,
    h2,
    word_count: words,
    images_total: imgs.length,
    images_missing_alt: imagesMissingAlt,
    links_internal: linksInternal,
    links_external: linksExternal,
    has_viewport: hasViewport,
    lang,
    structured_data: structuredData,
    open_graph: openGraph,
    score,
    issues,
  };
}
