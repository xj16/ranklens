"""Optional bring-your-own-key data adapters.

RankLens works 100% offline. These adapters are *opt-in* enrichment: if a
user has their own Semrush / Google Analytics key they can plug it in to
augment the local analysis. With no key configured, every adapter reports
``available == False`` and the app falls back to its offline signals -- no
adapter is ever required, and none of them cost anything unless the user
already pays for that third-party service.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AdapterResult:
    """Uniform envelope for adapter responses."""

    source: str
    available: bool
    data: dict = field(default_factory=dict)
    note: str = ""

    def as_dict(self) -> dict:
        return {"source": self.source, "available": self.available,
                "data": self.data, "note": self.note}


class SemrushAdapter:
    """Fetch keyword volume / difficulty from Semrush if a key is present.

    Reads ``SEMRUSH_API_KEY`` from the environment. Without it the adapter is
    inert and simply reports that offline mode is in effect.
    """

    ENDPOINT = "https://api.semrush.com/"

    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = api_key or os.environ.get("SEMRUSH_API_KEY")

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def keyword_overview(self, keyword: str, database: str = "us") -> AdapterResult:
        if not self.available:
            return AdapterResult(
                "semrush", False, {},
                "No SEMRUSH_API_KEY set; using offline heuristics only.")
        try:
            import requests

            resp = requests.get(
                self.ENDPOINT,
                params={
                    "type": "phrase_this",
                    "key": self.api_key,
                    "phrase": keyword,
                    "database": database,
                    "export_columns": "Ph,Nq,Cp,Kd",
                },
                timeout=15,
            )
            resp.raise_for_status()
            return AdapterResult("semrush", True, {"raw": resp.text})
        except Exception as exc:  # pragma: no cover - needs a real key/network
            return AdapterResult("semrush", False, {}, f"Semrush error: {exc}")


class GoogleAnalyticsAdapter:
    """Placeholder GA4 adapter driven by a service-account JSON path.

    Reads ``GA4_PROPERTY_ID`` and ``GOOGLE_APPLICATION_CREDENTIALS``. Without
    both, it stays inert. Kept intentionally light so the package has no hard
    dependency on the Google client libraries.
    """

    def __init__(self, property_id: Optional[str] = None,
                credentials_path: Optional[str] = None) -> None:
        self.property_id = property_id or os.environ.get("GA4_PROPERTY_ID")
        self.credentials_path = credentials_path or os.environ.get(
            "GOOGLE_APPLICATION_CREDENTIALS")

    @property
    def available(self) -> bool:
        return bool(self.property_id and self.credentials_path
                    and os.path.exists(self.credentials_path))

    def top_pages(self, days: int = 28) -> AdapterResult:
        if not self.available:
            return AdapterResult(
                "google_analytics", False, {},
                "GA4 not configured; set GA4_PROPERTY_ID and "
                "GOOGLE_APPLICATION_CREDENTIALS to enable.")
        try:  # pragma: no cover - requires real GA credentials
            from google.analytics.data_v1beta import BetaAnalyticsDataClient
            from google.analytics.data_v1beta.types import (
                DateRange, Dimension, Metric, RunReportRequest)

            client = BetaAnalyticsDataClient()
            request = RunReportRequest(
                property=f"properties/{self.property_id}",
                dimensions=[Dimension(name="pagePath")],
                metrics=[Metric(name="screenPageViews")],
                date_ranges=[DateRange(start_date=f"{days}daysAgo",
                                       end_date="today")],
            )
            report = client.run_report(request)
            rows = [
                {"page": r.dimension_values[0].value,
                 "views": r.metric_values[0].value}
                for r in report.rows
            ]
            return AdapterResult("google_analytics", True, {"rows": rows})
        except Exception as exc:
            return AdapterResult("google_analytics", False, {}, f"GA4 error: {exc}")


def available_adapters() -> dict[str, bool]:
    """Report which optional data sources are currently configured."""

    return {
        "semrush": SemrushAdapter().available,
        "google_analytics": GoogleAnalyticsAdapter().available,
    }
