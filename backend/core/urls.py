"""API URL routes for the core app (mounted under /api/)."""

from django.urls import path

from . import views

urlpatterns = [
    path("status/", views.status_view, name="status"),
    path("projects/", views.projects_view, name="projects"),
    path("projects/<int:project_id>/", views.project_detail, name="project-detail"),
    path("projects/<int:project_id>/crawl/", views.crawl_project, name="crawl-project"),
    path("projects/<int:project_id>/history/", views.project_history, name="project-history"),
    path("projects/<int:project_id>/cluster/", views.cluster_view, name="cluster"),
    path("projects/<int:project_id>/brief/", views.brief_view, name="brief"),
    path("crawls/<int:crawl_id>/", views.crawl_detail, name="crawl-detail"),
    path("audit/", views.quick_audit, name="quick-audit"),
]
