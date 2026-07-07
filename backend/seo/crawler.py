"""Site crawler with a graceful requests -> Selenium fallback.

The crawler is deliberately conservative: it stays on one host, respects an
optional ``robots.txt`` disallow list, caps the number of pages, and never
requires a browser. If JavaScript rendering is explicitly requested and
Selenium is installed, it will use a headless Chrome; otherwise it silently
falls back to a plain HTTP fetch. That keeps the whole package usable in CI
and on a machine with nothing but the standard library + ``requests``.
"""

from __future__ import annotations

import ipaddress
import re
import socket
import time
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Iterable, Optional
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.robotparser import RobotFileParser

DEFAULT_UA = "RankLensBot/0.1 (+https://github.com/xj16/ranklens)"
DEFAULT_TIMEOUT = 15
# Cap the number of bytes we read from any single response. A hostile or
# misconfigured server could otherwise stream an unbounded body and exhaust
# memory. 5 MB is generous for HTML while bounding the blast radius.
MAX_RESPONSE_BYTES = 5 * 1024 * 1024


class SSRFError(ValueError):
    """Raised when a URL resolves to a disallowed (private/loopback) address."""


def _is_blocked_ip(ip: str) -> bool:
    """True if ``ip`` is loopback, private, link-local, or otherwise reserved."""

    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return True  # not a parseable IP -> treat as blocked, fail closed
    return (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_reserved
        or addr.is_multicast
        or addr.is_unspecified
    )


def is_safe_public_url(url: str) -> bool:
    """Return True only if ``url`` is http(s) and resolves to a public IP.

    This is the SSRF guard for the network-touching endpoints (``/audit/url``,
    ``/crawl``). It blocks ``file://``/``ftp://`` schemes, hosts that resolve
    to loopback (``127.0.0.1``, ``localhost``), RFC 1918 private ranges, and
    cloud metadata endpoints (``169.254.169.254`` is link-local). DNS is
    resolved and *every* returned address must be public.
    """

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    host = parsed.hostname
    if not host:
        return False
    # A bare IP literal in the URL: check it directly.
    try:
        ipaddress.ip_address(host)
        return not _is_blocked_ip(host)
    except ValueError:
        pass
    # Hostname: resolve to every A/AAAA record and require all to be public.
    try:
        infos = socket.getaddrinfo(host, parsed.port or 0, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError, OSError):
        return False
    resolved = {info[4][0] for info in infos}
    if not resolved:
        return False
    return all(not _is_blocked_ip(ip) for ip in resolved)


def require_safe_url(url: str) -> None:
    """Raise :class:`SSRFError` if ``url`` is not a safe public target."""

    if not is_safe_public_url(url):
        raise SSRFError(f"Refusing to fetch non-public or unsupported URL: {url!r}")


@dataclass
class CrawlResult:
    """One fetched page."""

    url: str
    status: int
    html: str
    fetched_with: str = "requests"  # "requests" | "selenium" | "offline"
    elapsed_ms: int = 0
    error: Optional[str] = None
    depth: int = 0
    links: list[str] = field(default_factory=list)  # same-host internal links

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


def _read_capped(resp, limit: int = MAX_RESPONSE_BYTES) -> tuple[str, bool]:
    """Stream a response body up to ``limit`` bytes; report if truncated."""

    try:
        chunks: list[bytes] = []
        total = 0
        for chunk in resp.iter_content(chunk_size=64 * 1024):
            if not chunk:
                continue
            chunks.append(chunk)
            total += len(chunk)
            if total > limit:
                return b"".join(chunks)[:limit].decode(
                    resp.encoding or "utf-8", errors="replace"), True
        encoding = resp.encoding or "utf-8"
        return b"".join(chunks).decode(encoding, errors="replace"), False
    except Exception:
        # Fall back to the buffered body if streaming isn't available.
        return resp.text, False


def _fetch_requests(url: str, timeout: int, user_agent: str,
                   *, guard_ssrf: bool = True) -> CrawlResult:
    try:
        import requests
    except ImportError:  # pragma: no cover - requests is a declared dependency
        return CrawlResult(url, 0, "", fetched_with="offline",
                           error="requests not installed")
    if guard_ssrf and not is_safe_public_url(url):
        return CrawlResult(url, 0, "", fetched_with="requests",
                          error="blocked: non-public or unsupported URL (SSRF guard)")
    start = time.perf_counter()
    try:
        resp = requests.get(
            url,
            timeout=timeout,
            headers={"User-Agent": user_agent},
            allow_redirects=True,
            stream=True,
        )
        # A redirect can send us to a private address even when the original
        # host was public -- re-check the final URL before reading the body.
        if guard_ssrf and not is_safe_public_url(resp.url):
            resp.close()
            elapsed = int((time.perf_counter() - start) * 1000)
            return CrawlResult(resp.url, 0, "", fetched_with="requests",
                              elapsed_ms=elapsed,
                              error="blocked: redirect to non-public URL (SSRF guard)")
        content_type = resp.headers.get("Content-Type", "")
        if "html" in content_type or not content_type:
            html, _truncated = _read_capped(resp)
        else:
            html = ""
        resp.close()
        elapsed = int((time.perf_counter() - start) * 1000)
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
    guard_ssrf: bool = True,
) -> CrawlResult:
    """Fetch a single page.

    When ``render_js`` is True and Selenium + a browser are available, the page
    is rendered with headless Chrome; otherwise a plain HTTP GET is used. The
    SSRF guard (``guard_ssrf``) blocks private/loopback targets and is on by
    default; tests that fetch a mocked local URL pass ``guard_ssrf=False``.
    """

    if render_js:
        if guard_ssrf and not is_safe_public_url(url):
            return CrawlResult(url, 0, "", fetched_with="selenium",
                              error="blocked: non-public URL (SSRF guard)")
        rendered = _fetch_selenium(url, timeout, user_agent)
        if rendered is not None and rendered.ok:
            return rendered
        # fall through to requests when Selenium missing or failed
    return _fetch_requests(url, timeout, user_agent, guard_ssrf=guard_ssrf)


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
    guard_ssrf: bool = True,
) -> CrawlSession:
    """Breadth-first crawl starting at ``start_url``.

    Returns a :class:`CrawlSession` with every fetched page. Stays on the
    starting host by default and honours ``robots.txt`` disallow rules. Each
    page records its ``depth`` from the start URL and its same-host outbound
    ``links`` so callers can build an internal-link graph.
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
                           render_js=render_js, guard_ssrf=guard_ssrf)
        result.depth = depth
        session.pages.append(result)

        if delay:
            time.sleep(delay)

        if not result.ok:
            continue

        # Record same-host outbound links (for the internal-link graph) even at
        # max depth; only enqueue new frontier URLs while under the depth cap.
        same_host_links: list[str] = []
        for link in extract_links(result.html, result.url):
            if same_host_only and not _same_host(link, start_url):
                continue
            same_host_links.append(link)
            if depth < max_depth and link not in session.visited:
                queue.append((link, depth + 1))
        result.links = same_host_links

    return session


def normalize_url(url: str) -> str:
    """Add a scheme if missing and strip fragments."""

    url = url.strip()
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url
    return urldefrag(url).url
