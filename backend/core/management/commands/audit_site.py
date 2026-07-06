"""Management command: crawl + audit a site straight from the CLI.

    python manage.py audit_site https://example.com --name "Example" --max-pages 10

Creates (or reuses) a Project, runs a crawl, and prints a summary table.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand

from core.models import Project
from core.services import run_crawl


class Command(BaseCommand):
    help = "Crawl and audit a website, storing results in the database."

    def add_arguments(self, parser):
        parser.add_argument("url", help="Root URL of the site to audit.")
        parser.add_argument("--name", default="", help="Project name.")
        parser.add_argument("--max-pages", type=int, default=15)
        parser.add_argument("--max-depth", type=int, default=2)
        parser.add_argument("--render-js", action="store_true",
                           help="Use Selenium to render JS (if installed).")

    def handle(self, *args, **opts):
        url = opts["url"]
        name = opts["name"] or url
        project, _ = Project.objects.get_or_create(
            root_url=url, defaults={"name": name})
        self.stdout.write(f"Auditing {url} ...")

        crawl = run_crawl(
            project,
            max_pages=opts["max_pages"],
            max_depth=opts["max_depth"],
            render_js=opts["render_js"],
        )

        if crawl.status != "done":
            self.stderr.write(self.style.ERROR(f"Crawl {crawl.status}."))
            return

        self.stdout.write(self.style.SUCCESS(
            f"Crawled {crawl.pages_crawled} page(s); "
            f"average score {crawl.average_score}/100"))
        self.stdout.write("")
        self.stdout.write(f"{'SCORE':>6}  {'WORDS':>6}  URL")
        self.stdout.write("-" * 60)
        for page in crawl.pages.all():
            self.stdout.write(
                f"{page.score:>6}  {page.word_count:>6}  {page.url}")
            for issue in page.issues:
                if issue.get("severity") == "critical":
                    self.stdout.write(self.style.WARNING(
                        f"          ! {issue['message']}"))
