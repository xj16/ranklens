"""Persistence layer for RankLens.

A :class:`Project` groups everything for one website. Running an audit creates
a :class:`Crawl` with per-URL :class:`PageResult` rows; keyword work lives in
:class:`KeywordSet` / :class:`Cluster`; drafted briefs in :class:`Brief`.
"""

from __future__ import annotations

from django.db import models
from django.utils import timezone


class Project(models.Model):
    """One website / SEO workspace."""

    name = models.CharField(max_length=200)
    root_url = models.URLField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} ({self.root_url})"


class Crawl(models.Model):
    """A single audit run over a project's site."""

    STATUS = [
        ("pending", "Pending"),
        ("running", "Running"),
        ("done", "Done"),
        ("failed", "Failed"),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                related_name="crawls")
    status = models.CharField(max_length=10, choices=STATUS, default="pending")
    pages_crawled = models.PositiveIntegerField(default=0)
    average_score = models.FloatField(null=True, blank=True)
    link_graph = models.JSONField(default=dict, blank=True)
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"Crawl #{self.pk} of {self.project.name} [{self.status}]"

    def recompute_average(self) -> None:
        scores = list(self.pages.values_list("score", flat=True))
        self.average_score = round(sum(scores) / len(scores), 1) if scores else None


class PageResult(models.Model):
    """The audit outcome for a single URL within a crawl."""

    crawl = models.ForeignKey(Crawl, on_delete=models.CASCADE,
                              related_name="pages")
    url = models.URLField(max_length=1000)
    score = models.PositiveIntegerField(default=0)
    title = models.CharField(max_length=500, blank=True)
    word_count = models.PositiveIntegerField(default=0)
    issues = models.JSONField(default=list)
    signals = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-score"]

    def __str__(self) -> str:
        return f"{self.url} ({self.score}/100)"

    @property
    def critical_count(self) -> int:
        return sum(1 for i in self.issues if i.get("severity") == "critical")


class KeywordSet(models.Model):
    """A flat list of keywords submitted for clustering."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                related_name="keyword_sets")
    name = models.CharField(max_length=200)
    keywords = models.JSONField(default=list)
    backend_used = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} ({len(self.keywords)} keywords)"


class Cluster(models.Model):
    """A single topical cluster derived from a KeywordSet."""

    keyword_set = models.ForeignKey(KeywordSet, on_delete=models.CASCADE,
                                    related_name="clusters")
    label = models.CharField(max_length=200)
    keywords = models.JSONField(default=list)
    size = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-size", "label"]

    def __str__(self) -> str:
        return f"{self.label} ({self.size})"


class Brief(models.Model):
    """A drafted content brief."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                related_name="briefs")
    target_keyword = models.CharField(max_length=300)
    payload = models.JSONField(default=dict)
    generated_with = models.CharField(max_length=20, default="heuristics")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Brief: {self.target_keyword}"
