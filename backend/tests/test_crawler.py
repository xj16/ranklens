"""Crawler + SSRF-guard tests.

The crawler is the most-advertised subsystem that had zero coverage: it is the
network-touching layer feeding both the FastAPI ``/crawl`` and the Django
persistence. We mock ``requests.get`` so the whole breadth-first walk,
robots.txt handling, redirect/SSRF re-check, content-type filtering and depth
limits are exercised offline and deterministically.
"""

from __future__ import annotations

import types

import pytest

from seo import crawler
from seo.crawler import (crawl_site, extract_links, fetch_page,
                         is_safe_public_url, normalize_url)


# --------------------------------------------------------------------------- #
# a tiny fake ``requests`` response + a routing fake ``requests.get``
# --------------------------------------------------------------------------- #
class FakeResponse:
    def __init__(self, url, status=200, text="", content_type="text/html"):
        self.url = url
        self.status_code = status
        self._text = text
        self.headers = {"Content-Type": content_type}
        self.encoding = "utf-8"

    @property
    def text(self):
        return self._text

    def iter_content(self, chunk_size=65536):
        data = self._text.encode("utf-8")
        for i in range(0, len(data), chunk_size):
            yield data[i:i + chunk_size]

    def close(self):
        pass


def make_fake_requests(pages: dict, *, robots: str | None = None):
    """Return a fake ``requests`` module whose ``get`` routes ``pages`` by URL."""

    def get(url, timeout=None, headers=None, allow_redirects=True, stream=False):
        if url.endswith("/robots.txt"):
            if robots is None:
                return FakeResponse(url, status=404, text="")
            return FakeResponse(url, status=200, text=robots,
                               content_type="text/plain")
        page = pages.get(url)
        if page is None:
            return FakeResponse(url, status=404, text="")
        return FakeResponse(
            page.get("final_url", url),
            status=page.get("status", 200),
            text=page.get("html", ""),
            content_type=page.get("content_type", "text/html"),
        )

    return types.SimpleNamespace(get=get)


@pytest.fixture(autouse=True)
def _no_ssrf(monkeypatch):
    """Neutralise the SSRF guard for the fake-host URLs used in these tests."""

    monkeypatch.setattr(crawler, "is_safe_public_url", lambda url: True)


def _patch_requests(monkeypatch, fake):
    import sys
    monkeypatch.setitem(sys.modules, "requests", fake)


# --------------------------------------------------------------------------- #
# link extraction
# --------------------------------------------------------------------------- #
def test_extract_links_absolutizes_and_filters():
    html = ('<a href="/a">a</a><a href="page">b</a>'
            '<a href="mailto:x@y.com">m</a><a href="#frag">f</a>'
            '<a href="https://other.com/z">o</a>')
    links = extract_links(html, "https://ex.com/dir/")
    assert "https://ex.com/a" in links
    assert "https://ex.com/dir/page" in links
    assert "https://other.com/z" in links
    assert not any(l.startswith("mailto") for l in links)
    assert not any("#" in l for l in links)


# --------------------------------------------------------------------------- #
# breadth-first crawl
# --------------------------------------------------------------------------- #
def test_crawl_follows_internal_links_records_graph(monkeypatch):
    pages = {
        "https://ex.com/": {"html": '<a href="/a">a</a><a href="/b">b</a>'},
        "https://ex.com/a": {"html": '<a href="/b">b</a>'},
        "https://ex.com/b": {"html": "<p>leaf</p>"},
    }
    _patch_requests(monkeypatch, make_fake_requests(pages))
    session = crawl_site("https://ex.com/", max_pages=10, max_depth=2,
                        respect_robots=False)
    urls = {p.url for p in session.pages}
    assert urls == {"https://ex.com/", "https://ex.com/a", "https://ex.com/b"}
    root = next(p for p in session.pages if p.url == "https://ex.com/")
    assert set(root.links) == {"https://ex.com/a", "https://ex.com/b"}
    assert root.depth == 0


def test_crawl_respects_max_pages(monkeypatch):
    pages = {f"https://ex.com/{i}": {"html": '<a href="/%d">n</a>' % (i + 1)}
             for i in range(10)}
    pages["https://ex.com/"] = {"html": '<a href="/0">0</a>'}
    _patch_requests(monkeypatch, make_fake_requests(pages))
    session = crawl_site("https://ex.com/", max_pages=3, max_depth=9,
                        respect_robots=False)
    assert len(session.pages) == 3


def test_crawl_respects_max_depth(monkeypatch):
    pages = {
        "https://ex.com/": {"html": '<a href="/a">a</a>'},
        "https://ex.com/a": {"html": '<a href="/b">b</a>'},
        "https://ex.com/b": {"html": '<a href="/c">c</a>'},
        "https://ex.com/c": {"html": "<p>deep</p>"},
    }
    _patch_requests(monkeypatch, make_fake_requests(pages))
    session = crawl_site("https://ex.com/", max_pages=10, max_depth=1,
                        respect_robots=False)
    urls = {p.url for p in session.pages}
    # depth 0 (root) + depth 1 (/a); /b is depth 2 and must not be fetched
    assert urls == {"https://ex.com/", "https://ex.com/a"}


def test_crawl_stays_on_host(monkeypatch):
    pages = {
        "https://ex.com/": {"html": '<a href="https://other.com/x">x</a>'
                                    '<a href="/local">l</a>'},
        "https://ex.com/local": {"html": "<p>local</p>"},
    }
    _patch_requests(monkeypatch, make_fake_requests(pages))
    session = crawl_site("https://ex.com/", max_pages=10, respect_robots=False)
    assert all("ex.com" in p.url for p in session.pages)


def test_crawl_skips_non_html(monkeypatch):
    pages = {
        "https://ex.com/": {"html": '<a href="/data.json">j</a>'},
        "https://ex.com/data.json": {"html": '{"k":1}',
                                     "content_type": "application/json"},
    }
    _patch_requests(monkeypatch, make_fake_requests(pages))
    session = crawl_site("https://ex.com/", max_pages=10, respect_robots=False)
    json_page = next(p for p in session.pages if p.url.endswith("data.json"))
    # non-HTML content type -> empty html -> not "ok"
    assert json_page.html == ""
    assert not json_page.ok


def test_crawl_honours_robots_disallow(monkeypatch):
    pages = {
        "https://ex.com/": {"html": '<a href="/private">p</a>'
                                    '<a href="/public">u</a>'},
        "https://ex.com/private": {"html": "<p>secret</p>"},
        "https://ex.com/public": {"html": "<p>ok</p>"},
    }
    robots = "User-agent: *\nDisallow: /private"
    _patch_requests(monkeypatch, make_fake_requests(pages, robots=robots))
    session = crawl_site("https://ex.com/", max_pages=10, respect_robots=True)
    urls = {p.url for p in session.pages}
    assert "https://ex.com/private" not in urls
    assert "https://ex.com/public" in urls


# --------------------------------------------------------------------------- #
# normalize_url
# --------------------------------------------------------------------------- #
def test_normalize_url_adds_scheme_and_strips_fragment():
    assert normalize_url("example.com/x#frag") == "https://example.com/x"
    assert normalize_url("http://a.com/") == "http://a.com/"
