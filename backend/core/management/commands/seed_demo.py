"""Seed demo data so the admin/API has something to show immediately.

Creates a demo Project, a clustered KeywordSet, and a sample Brief -- all
generated offline by the local engine, no network required.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand

from core.models import Project
from core.services import cluster_and_store, draft_and_store

DEMO_KEYWORDS = [
    "best running shoes",
    "top running shoes for men",
    "running shoes review",
    "how to bake sourdough bread",
    "sourdough bread recipe",
    "sourdough starter guide",
    "electric car charging stations",
    "ev charging near me",
    "keyword research tools",
    "free keyword research",
]


class Command(BaseCommand):
    help = "Populate the database with a demo project, keyword clusters and a brief."

    def handle(self, *args, **opts):
        project, created = Project.objects.get_or_create(
            root_url="https://demo.ranklens.local",
            defaults={"name": "RankLens Demo"},
        )
        if created:
            self.stdout.write(self.style.SUCCESS("Created demo project."))

        kset = cluster_and_store(
            project, "Demo keyword universe", DEMO_KEYWORDS, threshold=0.2)
        self.stdout.write(
            f"Clustered {len(DEMO_KEYWORDS)} keywords into "
            f"{kset.clusters.count()} topic(s) using '{kset.backend_used}'.")

        brief = draft_and_store(
            project, "sourdough bread recipe",
            related_keywords=["sourdough starter guide", "how to bake sourdough bread"],
        )
        self.stdout.write(f"Drafted brief: {brief.target_keyword}")
        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Run the server and open /admin/ or /api/status/."))
