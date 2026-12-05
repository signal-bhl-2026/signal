"""API views for posts."""
from rest_framework import generics

from locations.utils import CITY_SEARCH_ALIASES, normalize_text

from .models import Post
from .serializers import PostSerializer


class PostListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/posts/  -> list posts, newest first.
                         Optional filters: ?city_id=&area_id=&city=&area=&category=
    POST /api/posts/  -> create a post using city_id and optional area_id.
    """

    serializer_class = PostSerializer

    def get_queryset(self):
        """Return posts newest first, filtered by any query params given."""
        queryset = Post.objects.select_related('city', 'area').order_by('-created_at')
        params = self.request.query_params

        city_id = params.get('city_id', '').strip()
        area_id = params.get('area_id', '').strip()
        city = params.get('city', '').strip()
        area = params.get('area', '').strip()
        category = params.get('category', '').strip()

        if city_id:
            if city_id.isdigit():
                queryset = queryset.filter(city_id=int(city_id))
            else:
                return queryset.none()
        elif city:
            norm_city = normalize_text(city)
            norm_city = CITY_SEARCH_ALIASES.get(norm_city, norm_city)
            queryset = queryset.filter(city__normalized_name=norm_city)

        if area_id:
            if area_id.isdigit():
                queryset = queryset.filter(area_id=int(area_id))
            else:
                return queryset.none()
        elif area:
            norm_area = normalize_text(area)
            queryset = queryset.filter(area__normalized_name=norm_area)

        if category:
            queryset = queryset.filter(category=category.lower())

        return queryset
