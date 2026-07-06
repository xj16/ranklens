"""On-page SEO auditing.

Parses raw HTML and produces a structured :class:`PageAudit`: extracted
signals (title, meta description, headings, images, links, word count, ...),
a list of graded :class:`Issue` findings, and an overall 0-100 score. Uses
only the standard-library HTML parser so it runs anywhere.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import urlparse

# ---------------------------------------------------------------------------
# tunable thresholds (public so callers / tests can reference them)
# ---------------------------------------------------------------------------
TITLE_MIN, TITLE_MAX = 30, 60
META_MIN, META_MAX = 70, 160
MIN_WORDS = 300
SEVERITY_WEIGHTS = {"critical": 25, "warning": 10, "info": 3}


@dataclass
class Issue:
    """A single audit finding."""

    code: str
    severity: str  # "critical" | "warning" | "info"
    message: str

    def as_dict(self) -> dict:
        return {"code": self.code, "severity": self.severity, "message": self.message}


@dataclass
class PageAudit:
    """Structured result of auditing one page."""

    url: str = ""
    title: Optional[str] = None
    meta_description: Optional[str] = None
    canonical: Optional[str] = None
    meta_robots: Optional[str] = None
    h1: list[str] = field(default_factory=list)
    h2: list[str] = field(default_factory=list)
    word_count: int = 0
    images_total: int = 0
    images_missing_alt: int = 0
    links_internal: int = 0
    links_external: int = 0
    has_viewport: bool = False
    lang: Optional[str] = None
    structured_data: bool = False
    open_graph: bool = False
    issues: list[Issue] = field(default_factory=list)
    score: int = 0

    def as_dict(self) -> dict:
        d = {
            "url": self.url,
            "title": self.title,
            "meta_description": self.meta_description,
            "canonical": self.canonical,
            "meta_robots": self.meta_robots,
            "h1": self.h1,
            "h2": self.h2,
            "word_count": self.word_count,
            "images_total": self.images_total,
            "images_missing_alt": self.images_missing_alt,
            "links_internal": self.links_internal,
            "links_external": self.links_external,
            "has_viewport": self.has_viewport,
            "lang": self.lang,
            "structured_data": self.structured_data,
            "open_graph": self.open_graph,
            "score": self.score,
            "issues": [i.as_dict() for i in self.issues],
        }
        return d


class _SEOParser(HTMLParser):
    """Single-pass extractor for the signals we care about."""

    _SKIP_TEXT_TAGS = {"script", "style", "noscript", "template"}
    _BLOCK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6",
              "article", "section", "br"}

    def __init__(self, base_url: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.base_host = urlparse(base_url).netloc.lower() if base_url else ""

        self.title: Optional[str] = None
        self.meta_description: Optional[str] = None
        self.canonical: Optional[str] = None
        self.meta_robots: Optional[str] = None
        self.has_viewport = False
        self.lang: Optional[str] = None
        self.structured_data = False
        self.open_graph = False

        self.h1: list[str] = []
        self.h2: list[str] = []
        self.images_total = 0
        self.images_missing_alt = 0
        self.links_internal = 0
        self.links_external = 0

        self._text_parts: list[str] = []
        self._skip_depth = 0
        self._capture_tag: Optional[str] = None
        self._capture_buf: list[str] = []

    # -- tag handling -------------------------------------------------------
    def handle_starttag(self, tag, attrs):
        adict = {k.lower(): (v or "") for k, v in attrs}

        if tag in self._SKIP_TEXT_TAGS:
            self._skip_depth += 1
            if tag == "script" and adict.get("type", "").lower() == "application/ld+json":
                self.structured_data = True
            return

        if tag == "html" and "lang" in adict:
            self.lang = adict["lang"] or None
        elif tag == "title":
            self._capture_tag = "title"
            self._capture_buf = []
        elif tag in ("h1", "h2"):
            self._capture_tag = tag
            self._capture_buf = []
        elif tag == "meta":
            name = adict.get("name", "").lower()
            prop = adict.get("property", "").lower()
            content = adict.get("content", "")
            if name == "description":
                self.meta_description = content.strip()
            elif name == "viewport":
                self.has_viewport = True
            elif name == "robots":
                self.meta_robots = content.strip()
            if prop.startswith("og:"):
                self.open_graph = True
        elif tag == "link":
            if adict.get("rel", "").lower() == "canonical":
                self.canonical = adict.get("href", "").strip() or None
        elif tag == "img":
            self.images_total += 1
            if not adict.get("alt", "").strip():
                self.images_missing_alt += 1
        elif tag == "a":
            href = adict.get("href", "").strip()
            self._classify_link(href)

        if tag in self._BLOCK:
            self._text_parts.append(" ")

    def handle_startendtag(self, tag, attrs):
        # self-closing <img/>, <meta/>, <link/>
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in self._SKIP_TEXT_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._capture_tag == tag or (self._capture_tag == "title" and tag == "title"):
            text = " ".join("".join(self._capture_buf).split())
            if tag == "title":
                self.title = text or None
            elif tag == "h1":
                if text:
                    self.h1.append(text)
            elif tag == "h2":
                if text:
                    self.h2.append(text)
            self._capture_tag = None
            self._capture_buf = []

    def handle_data(self, data):
        if self._skip_depth > 0:
            return
        if self._capture_tag is not None:
            self._capture_buf.append(data)
        self._text_parts.append(data)

    # -- helpers ------------------------------------------------------------
    def _classify_link(self, href: str) -> None:
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            return
        host = urlparse(href).netloc.lower()
        if not host or (self.base_host and host == self.base_host):
            self.links_internal += 1
        elif href.startswith(("http://", "https://")):
            self.links_external += 1
        else:
            self.links_internal += 1  # relative path

    @property
    def visible_text(self) -> str:
        return " ".join("".join(self._text_parts).split())

    @property
    def word_count(self) -> int:
        text = self.visible_text
        return len(re.findall(r"\b\w[\w'-]*\b", text)) if text else 0


def _grade(parser: _SEOParser, url: str) -> PageAudit:
    audit = PageAudit(
        url=url,
        title=parser.title,
        meta_description=parser.meta_description,
        canonical=parser.canonical,
        meta_robots=parser.meta_robots,
        h1=parser.h1,
        h2=parser.h2,
        word_count=parser.word_count,
        images_total=parser.images_total,
        images_missing_alt=parser.images_missing_alt,
        links_internal=parser.links_internal,
        links_external=parser.links_external,
        has_viewport=parser.has_viewport,
        lang=parser.lang,
        structured_data=parser.structured_data,
        open_graph=parser.open_graph,
    )
    issues: list[Issue] = []

    # --- title ---
    if not audit.title:
        issues.append(Issue("title.missing", "critical", "Page has no <title> tag."))
    else:
        n = len(audit.title)
        if n < TITLE_MIN:
            issues.append(Issue("title.short", "warning",
                                f"Title is short ({n} chars); aim for {TITLE_MIN}-{TITLE_MAX}."))
        elif n > TITLE_MAX:
            issues.append(Issue("title.long", "warning",
                                f"Title is long ({n} chars); aim for {TITLE_MIN}-{TITLE_MAX}."))

    # --- meta description ---
    if not audit.meta_description:
        issues.append(Issue("meta.missing", "warning", "Missing meta description."))
    else:
        n = len(audit.meta_description)
        if n < META_MIN:
            issues.append(Issue("meta.short", "info",
                                f"Meta description is short ({n} chars); aim for {META_MIN}-{META_MAX}."))
        elif n > META_MAX:
            issues.append(Issue("meta.long", "info",
                                f"Meta description is long ({n} chars); aim for {META_MIN}-{META_MAX}."))

    # --- headings ---
    if len(audit.h1) == 0:
        issues.append(Issue("h1.missing", "critical", "Page has no <h1> heading."))
    elif len(audit.h1) > 1:
        issues.append(Issue("h1.multiple", "warning",
                            f"Page has {len(audit.h1)} <h1> tags; use exactly one."))
    if len(audit.h2) == 0 and audit.word_count > MIN_WORDS:
        issues.append(Issue("h2.missing", "info",
                            "Long page has no <h2> subheadings to structure content."))

    # --- content ---
    if audit.word_count < MIN_WORDS:
        issues.append(Issue("content.thin", "warning",
                            f"Thin content ({audit.word_count} words); aim for {MIN_WORDS}+."))

    # --- images ---
    if audit.images_missing_alt:
        sev = "warning" if audit.images_missing_alt > 2 else "info"
        issues.append(Issue("img.alt", sev,
                            f"{audit.images_missing_alt} image(s) missing alt text."))

    # --- technical ---
    if not audit.has_viewport:
        issues.append(Issue("viewport.missing", "warning",
                            "No responsive viewport meta tag (mobile-unfriendly)."))
    if not audit.canonical:
        issues.append(Issue("canonical.missing", "info", "No canonical link element."))
    if not audit.lang:
        issues.append(Issue("lang.missing", "info", "No lang attribute on <html>."))
    if not audit.open_graph:
        issues.append(Issue("og.missing", "info",
                            "No Open Graph tags for rich social sharing."))
    if audit.meta_robots and "noindex" in audit.meta_robots.lower():
        issues.append(Issue("robots.noindex", "critical",
                            "Page is set to noindex and will be excluded from search."))

    audit.issues = issues
    audit.score = _score(issues)
    return audit


def _score(issues: list[Issue]) -> int:
    penalty = sum(SEVERITY_WEIGHTS.get(i.severity, 0) for i in issues)
    return max(0, 100 - penalty)


def audit_html(html: str, url: str = "") -> PageAudit:
    """Audit a raw HTML string. This is the pure, offline entry point."""

    parser = _SEOParser(base_url=url)
    if html:
        try:
            parser.feed(html)
        except Exception:  # pragma: no cover - malformed HTML shouldn't crash
            pass
    return _grade(parser, url)


def audit_page(url: str, *, render_js: bool = False) -> PageAudit:
    """Fetch ``url`` and audit it. Requires network access."""

    from .crawler import fetch_page

    result = fetch_page(url, render_js=render_js)
    if not result.ok:
        audit = PageAudit(url=url)
        audit.issues = [Issue("fetch.failed", "critical",
                              f"Could not fetch page: {result.error or result.status}")]
        audit.score = 0
        return audit
    return audit_html(result.html, url=result.url)
