from django.contrib import admin

from .models import Brief, Cluster, Crawl, KeywordSet, PageResult, Project


class CrawlInline(admin.TabularInline):
    model = Crawl
    extra = 0
    readonly_fields = ("status", "pages_crawled", "average_score",
                       "started_at", "finished_at")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "root_url", "created_at")
    search_fields = ("name", "root_url")
    inlines = [CrawlInline]


class PageResultInline(admin.TabularInline):
    model = PageResult
    extra = 0
    readonly_fields = ("url", "score", "word_count", "title")
    fields = ("url", "score", "word_count", "title")


@admin.register(Crawl)
class CrawlAdmin(admin.ModelAdmin):
    list_display = ("id", "project", "status", "pages_crawled",
                   "average_score", "started_at")
    list_filter = ("status",)
    inlines = [PageResultInline]


@admin.register(PageResult)
class PageResultAdmin(admin.ModelAdmin):
    list_display = ("url", "score", "word_count", "critical_count")
    search_fields = ("url", "title")


class ClusterInline(admin.TabularInline):
    model = Cluster
    extra = 0
    readonly_fields = ("label", "size", "keywords")


@admin.register(KeywordSet)
class KeywordSetAdmin(admin.ModelAdmin):
    list_display = ("name", "project", "backend_used", "created_at")
    inlines = [ClusterInline]


@admin.register(Brief)
class BriefAdmin(admin.ModelAdmin):
    list_display = ("target_keyword", "project", "generated_with", "created_at")
    search_fields = ("target_keyword",)
