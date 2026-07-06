"""Pytest bootstrap.

Ensures the backend directory is importable and configures Django only when
pytest-django is present. The pure-engine tests (audit/clustering/briefs) do
not need Django and run even if it is not installed; the integration tests are
marked with ``django_db`` and are skipped automatically otherwise.
"""

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ranklens_project.settings")
# force SQLite for the test run regardless of local env
os.environ.pop("DATABASE_URL", None)
os.environ.pop("POSTGRES_DB", None)
