"""API views for posts. See backend/README.md for full endpoint docs."""
from rest_framework import generics

from .models import Post
from .serializers import PostSerializer


class PostListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/posts/  -> list posts, newest first.
                         Optional filters: ?city=&district=&category=
    POST /api/posts/  -> create a post.
    """

    serializer_class = PostSerializer

    def get_queryset(self):
        """Return posts newest first, filtered by any query params given.

        city / district: case-insensitive exact match.
        category: exact match on the category value.
        Empty params are ignored.
        """
        queryset = Post.objects.all().order_by('-created_at')
        params = self.request.query_params

        city = params.get('city', '').strip()
        district = params.get('district', '').strip()
        category = params.get('category', '').strip()

        if city:
            queryset = queryset.filter(city__iexact=city)
        if district:
            queryset = queryset.filter(district__iexact=district)
        if category:
            queryset = queryset.filter(category=category.lower())

        return queryset
