"""SSRF-guard tests — the security-critical gate on network-touching endpoints.

These run the *real* :func:`seo.crawler.is_safe_public_url` (no monkeypatch) and
verify that loopback, private, link-local (cloud-metadata), reserved and
non-http targets are refused, while genuine public IP literals pass. A separate
test proves a public URL that *redirects* to a private address is still blocked
after the redirect.
"""

from __future__ import annotations

import types

import pytest

from seo import crawler
from seo.crawler import fetch_page, is_safe_public_url


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/",
    "http://localhost/admin",
    "http://169.254.169.254/latest/meta-data/",   # AWS metadata (link-local)
    "http://10.0.0.5/",                            # RFC1918
    "http://192.168.1.1/",
    "http://172.16.0.1/",
    "http://0.0.0.0/",                             # unspecified
    "file:///etc/passwd",                          # non-http scheme
    "ftp://example.com/",
    "http://[::1]/",                               # IPv6 loopback
    "https://[fd00::1]/",                          # IPv6 unique-local
    "not-a-url",
])
def test_blocked_targets(url):
    assert is_safe_public_url(url) is False


@pytest.mark.parametrize("url", [
    "https://8.8.8.8/",
    "http://1.1.1.1/",
    "https://[2001:4860:4860::8888]/",
])
def test_public_ip_literals_allowed(url):
    assert is_safe_public_url(url) is True


def test_hostname_resolving_to_loopback_blocked(monkeypatch):
    # A hostname that DNS-resolves only to 127.0.0.1 must be refused even though
    # the literal looks like an ordinary domain.
    def fake_getaddrinfo(host, port, *a, **k):
        return [(2, 1, 6, "", ("127.0.0.1", 0))]
    monkeypatch.setattr(crawler.socket, "getaddrinfo", fake_getaddrinfo)
    assert is_safe_public_url("http://sneaky.internal.example/") is False


def test_hostname_resolving_to_public_allowed(monkeypatch):
    def fake_getaddrinfo(host, port, *a, **k):
        return [(2, 1, 6, "", ("93.184.216.34", 0))]
    monkeypatch.setattr(crawler.socket, "getaddrinfo", fake_getaddrinfo)
    assert is_safe_public_url("http://example.com/") is True


def test_fetch_blocks_before_network(monkeypatch):
    called = {"n": 0}

    def get(*a, **k):
        called["n"] += 1
        raise AssertionError("network should not be reached")

    import sys
    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(get=get))
    result = fetch_page("http://127.0.0.1/", guard_ssrf=True)
    assert not result.ok
    assert "SSRF" in (result.error or "")
    assert called["n"] == 0


def test_redirect_to_private_is_blocked(monkeypatch):
    class Resp:
        url = "http://127.0.0.1/secret"      # public host redirected here
        status_code = 200
        headers = {"Content-Type": "text/html"}
        encoding = "utf-8"
        text = "<h1>internal</h1>"

        def iter_content(self, chunk_size=65536):
            yield b"<h1>internal</h1>"

        def close(self):
            pass

    def get(url, **k):
        return Resp()

    import sys
    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(get=get))
    # host itself is a public literal so the pre-check passes; the post-redirect
    # URL is loopback and must be caught.
    result = fetch_page("https://93.184.216.34/", guard_ssrf=True)
    assert not result.ok
    assert "SSRF" in (result.error or "")
