"""URLs for the posts app (mounted under /api/ in config/urls.py)."""
from django.urls import path

from .views import PostListCreateView

urlpatterns = [
    path('posts/', PostListCreateView.as_view(), name='post-list-create'),
]
