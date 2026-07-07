"""Django settings for the RankLens project.

Designed to run out-of-the-box with zero external services: SQLite by default,
switching to PostgreSQL automatically when ``DATABASE_URL`` (or the individual
``POSTGRES_*`` variables) are present. No secret is required to boot in dev.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-insecure-key-change-me-in-production-0123456789",
)
# DEBUG defaults ON only for local dev; production images set DJANGO_DEBUG=0.
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

# ALLOWED_HOSTS: permissive localhost defaults in DEBUG, but require an explicit
# allow-list once DEBUG is off. Never silently ships as "*" in production.
_default_hosts = "localhost,127.0.0.1,[::1]" if DEBUG else ""
ALLOWED_HOSTS = [h.strip() for h in os.environ.get(
    "DJANGO_ALLOWED_HOSTS", _default_hosts).split(",") if h.strip()]

# Optional bearer token guarding the write endpoints (inert unless set).
RANKLENS_API_TOKEN = os.environ.get("RANKLENS_API_TOKEN", "")

# Per-IP rate limit for the JSON API (requests / window-seconds).
RANKLENS_RATE_LIMIT = int(os.environ.get("RANKLENS_RATE_LIMIT", "60"))
RANKLENS_RATE_WINDOW = float(os.environ.get("RANKLENS_RATE_WINDOW", "60"))

# Production security headers (no-ops in DEBUG). Enable HSTS / secure cookies
# behind TLS by setting DJANGO_SECURE=1.
if os.environ.get("DJANGO_SECURE", "0") == "1":
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_CONTENT_TYPE_NOSNIFF = True

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.RateLimitMiddleware",
    "core.middleware.ApiTokenMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "ranklens_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "ranklens_project.wsgi.application"


def _database_config() -> dict:
    """Use PostgreSQL when configured, otherwise fall back to SQLite."""

    url = os.environ.get("DATABASE_URL")
    pg_name = os.environ.get("POSTGRES_DB")
    if url and url.startswith("postgres"):
        # minimal DSN parse to avoid a hard dependency on dj-database-url
        from urllib.parse import urlparse

        parsed = urlparse(url)
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": parsed.path.lstrip("/"),
            "USER": parsed.username or "",
            "PASSWORD": parsed.password or "",
            "HOST": parsed.hostname or "localhost",
            "PORT": str(parsed.port or 5432),
        }
    if pg_name:
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": pg_name,
            "USER": os.environ.get("POSTGRES_USER", "postgres"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        }
    return {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(BASE_DIR / "db.sqlite3"),
    }


DATABASES = {"default": _database_config()}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation."
             "UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# CORS: the FastAPI service and Vite dev server call Django in local dev.
CORS_ALLOWED_ORIGINS = os.environ.get(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
).split(",")
