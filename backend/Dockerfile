# Backend image runs both the Django admin/API (via gunicorn) and, optionally,
# the FastAPI service. Default CMD starts FastAPI; override for Django.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install base deps first for better layer caching.
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt gunicorn

COPY . .

# Collect Django static files (safe even when serving FastAPI).
RUN python manage.py collectstatic --noinput || true

EXPOSE 8000

# Default: the interactive FastAPI service the frontend talks to.
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
