"""Lightweight security middleware for the JSON API.

Two dependency-free protections, both scoped to write requests under ``/api/``
so the admin and read endpoints stay fast:

* **RateLimitMiddleware** — a per-IP sliding-window limiter. Process-local
  (fine for a single node; front with nginx/Redis for a cluster). Tuned via
  ``RANKLENS_RATE_LIMIT`` / ``RANKLENS_RATE_WINDOW``.
* **ApiTokenMiddleware** — an optional bearer-token gate on ``/api/`` write
  methods. Inert unless ``RANKLENS_API_TOKEN`` is set, keeping the default
  developer experience zero-config.
"""

from __future__ import annotations

import hmac
import time
from collections import defaultdict, deque

from django.conf import settings
from django.http import JsonResponse

_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _client_ip(request) -> str:
    fwd = request.META.get("HTTP_X_FORWARDED_FOR")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


class RateLimitMiddleware:
    """Per-IP sliding-window rate limit on ``/api/`` write requests."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.limit = int(getattr(settings, "RANKLENS_RATE_LIMIT", 60))
        self.window = float(getattr(settings, "RANKLENS_RATE_WINDOW", 60))
        self._hits: dict[str, deque] = defaultdict(deque)

    def __call__(self, request):
        if (self.limit > 0 and request.method in _WRITE_METHODS
                and request.path.startswith("/api/")):
            ip = _client_ip(request)
            now = time.monotonic()
            bucket = self._hits[ip]
            cutoff = now - self.window
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                retry = max(1, int(bucket[0] + self.window - now))
                resp = JsonResponse(
                    {"error": "Rate limit exceeded. Slow down."}, status=429)
                resp["Retry-After"] = str(retry)
                return resp
            bucket.append(now)
        return self.get_response(request)


class ApiTokenMiddleware:
    """Optional bearer-token gate on ``/api/`` write requests."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.token = getattr(settings, "RANKLENS_API_TOKEN", "") or ""

    def __call__(self, request):
        if (self.token and request.method in _WRITE_METHODS
                and request.path.startswith("/api/")):
            header = request.META.get("HTTP_AUTHORIZATION", "")
            # constant-time compare to avoid a token-length/timing side channel
            if not hmac.compare_digest(header, f"Bearer {self.token}"):
                return JsonResponse(
                    {"error": "Invalid or missing API token."}, status=401)
        return self.get_response(request)
