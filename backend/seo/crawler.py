"""Site crawler with a graceful requests -> Selenium fallback.

The crawler is deliberately conservative: it stays on one host, respects an
optional ``robots.txt`` disallow list, caps the number of pages, and never
requires a browser. If JavaScript rendering is explicitly requested and
Selenium is installed, it will use a headless Chrome; otherwise it silently
falls back to a plain HTTP fetch. That keeps the whole package usable in CI
and on a machine with nothing but the standard library + ``requests``.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Iterable, Optional
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.robotparser import RobotFileParser

DEFAULT_UA = "RankLensBot/0.1 (+https://github.com/xj16/ranklens)"
DEFAULT_TIMEOUT = 15


@dataclass
class CrawlResult:
    """One fetched page."""

    url: str
    status: int
    html: str
    fetched_with: str = "requests"  # "requests" | "selenium" | "offline"
    elapsed_ms: int = 0
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None and 200 <= self.status < 400 and bool(self.html)


class _LinkExtractor(HTMLParser):
    """Collect ``href`` values from anchor tags without an external parser."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        if tag != "a":
            return
        for name, value in attrs:
            if name == "href" and value:
                self.links.append(value)


def extract_links(html: str, base_url: str) -> list[str]:
    """Return absolute, de-fragmented links found in ``html``."""

    parser = _LinkExtractor()
    try:
        parser.feed(html)
    except Exception:  # pragma: no cover - defensive against malformed HTML
        return []
    seen: dict[str, None] = {}
    for href in parser.links:
        href = href.strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        absolute = urldefrag(urljoin(base_url, href)).url
        if absolute.startswith(("http://", "https://")):
            seen.setdefault(absolute, None)
    return list(seen)


def _same_host(a: str, b: str) -> bool:
    return urlparse(a).netloc.lower() == urlparse(b).netloc.lower()


def _fetch_requests(url: str, timeout: int, user_agent: str) -> CrawlResult:
    try:
        import requests
    except ImportError:  # pragma: no cover - requests is a declared dependency
        return CrawlResult(url, 0, "", fetched_with="offline",
                           error="requests not installed")
    start = time.perf_counter()
    try:
        resp = requests.get(
            url,
            timeout=timeout,
            headers={"User-Agent": user_agent},
            allow_redirects=True,
        )
        elapsed = int((time.perf_counter() - start) * 1000)
        content_type = resp.headers.get("Content-Type", "")
        html = resp.text if "html" in content_type or not content_type else ""
        return CrawlResult(resp.url, resp.status_code, html,
                          fetched_with="requests", elapsed_ms=elapsed)
    except Exception as exc:  # network failures, DNS, TLS, ...
        elapsed = int((time.perf_counter() - start) * 1000)
        return CrawlResult(url, 0, "", fetched_with="requests",
                          elapsed_ms=elapsed, error=str(exc))


def _fetch_selenium(url: str, timeout: int, user_agent: str) -> Optional[CrawlResult]:
    """Render ``url`` with headless Chrome. Returns None if Selenium is absent."""

    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
    except ImportError:
        return None
    start = time.perf_counter()
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument(f"--user-agent={user_agent}")
    driver = None
    try:
        driver = webdriver.Chrome(options=options)
        driver.set_page_load_timeout(timeout)
        driver.get(url)
        html = driver.page_source
        elapsed = int((time.perf_counter() - start) * 1000)
        return CrawlResult(url, 200, html, fetched_with="selenium", elapsed_ms=elapsed)
    except Exception as exc:  # pragma: no cover - needs a real browser
        elapsed = int((time.perf_counter() - start) * 1000)
        return CrawlResult(url, 0, "", fetched_with="selenium",
                          elapsed_ms=elapsed, error=str(exc))
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass


def fetch_page(
    url: str,
    *,
    timeout: int = DEFAULT_TIMEOUT,
    user_agent: str = DEFAULT_UA,
    render_js: bool = False,
) -> CrawlResult:
    """Fetch a single page.

    When ``render_js`` is True and Selenium + a browser are available, the page
    is rendered with headless Chrome; otherwise a plain HTTP GET is used.
    """

    if render_js:
        rendered = _fetch_selenium(url, timeout, user_agent)
        if rendered is not None and rendered.ok:
            return rendered
        # fall through to requests when Selenium missing or failed
    return _fetch_requests(url, timeout, user_agent)


def _build_robots(start_url: str, user_agent: str) -> Optional[RobotFileParser]:
    parsed = urlparse(start_url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = RobotFileParser()
    try:
        import requests

        resp = requests.get(robots_url, timeout=5,
                           headers={"User-Agent": user_agent})
        if resp.status_code >= 400:
            return None
        rp.parse(resp.text.splitlines())
        return rp
    except Exception:
        return None


@dataclass
class CrawlSession:
    """Accumulated state / summary for a whole-site crawl."""

    start_url: str
    pages: list[CrawlResult] = field(default_factory=list)
    visited: set[str] = field(default_factory=set)

    @property
    def ok_pages(self) -> list[CrawlResult]:
        return [p for p in self.pages if p.ok]


def crawl_site(
    start_url: str,
    *,
    max_pages: int = 20,
    max_depth: int = 2,
    same_host_only: bool = True,
    respect_robots: bool = True,
    delay: float = 0.0,
    timeout: int = DEFAULT_TIMEOUT,
    user_agent: str = DEFAULT_UA,
    render_js: bool = False,
) -> CrawlSession:
    """Breadth-first crawl starting at ``start_url``.

    Returns a :class:`CrawlSession` with every fetched page. Stays on the
    starting host by default and honours ``robots.txt`` disallow rules.
    """

    session = CrawlSession(start_url=start_url)
    robots = _build_robots(start_url, user_agent) if respect_robots else None

    # queue of (url, depth)
    queue: list[tuple[str, int]] = [(urldefrag(start_url).url, 0)]

    while queue and len(session.pages) < max_pages:
        url, depth = queue.pop(0)
        if url in session.visited:
            continue
        session.visited.add(url)

        if robots is not None and not robots.can_fetch(user_agent, url):
            continue

        result = fetch_page(url, timeout=timeout, user_agent=user_agent,
                           render_js=render_js)
        session.pages.append(result)

        if delay:
            time.sleep(delay)

        if depth >= max_depth or not result.ok:
            continue

        for link in extract_links(result.html, result.url):
            if link in session.visited:
                continue
            if same_host_only and not _same_host(link, start_url):
                continue
            queue.append((link, depth + 1))

    return session


def normalize_url(url: str) -> str:
    """Add a scheme if missing and strip fragments."""

    url = url.strip()
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url
    return urldefrag(url).url
