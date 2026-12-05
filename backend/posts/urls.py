"""URLs for the posts app (mounted under /api/ in config/urls.py)."""
from django.urls import path

from .views import PostListCreateView, PostSyncView

urlpatterns = [
    path('posts/', PostListCreateView.as_view(), name='post-list-create'),
    path('posts/sync/', PostSyncView.as_view(), name='post-sync'),
]
