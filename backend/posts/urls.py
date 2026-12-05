"""URLs for the posts app (mounted under /api/ in config/urls.py)."""
from django.urls import path

from .views import AIReportView, PostListCreateView, PostSyncView

urlpatterns = [
    path('posts/', PostListCreateView.as_view(), name='post-list-create'),
    path('posts/sync/', PostSyncView.as_view(), name='post-sync'),
    path('ai-report/', AIReportView.as_view(), name='ai-report'),
]
