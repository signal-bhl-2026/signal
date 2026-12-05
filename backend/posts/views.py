"""API views for posts."""
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from locations.utils import CITY_SEARCH_ALIASES, normalize_text

from .models import Post
from .serializers import PostSerializer
from .services.ai_report import cluster_posts, generate_ai_summary

DEFAULT_REPORT_HOURS = 24
MAX_REPORT_HOURS = 24 * 7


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


class AIReportView(APIView):
    """
    GET /api/ai-report/?city=Warsaw&district=Mokotów&hours=24&question=Are+there+outages?

    city      optional, defaults to "Warsaw" (case-insensitive)
    district  optional (case-insensitive)
    hours     optional, look-back window, 1..168, default 24
    question  optional free-text question for the AI
    """

    def get(self, request):
        params = request.query_params
        city = params.get('city', '').strip() or 'Warsaw'
        district = params.get('district', '').strip() or None
        question = params.get('question', '').strip() or None

        try:
            hours = int(params.get('hours', DEFAULT_REPORT_HOURS))
        except (TypeError, ValueError):
            hours = DEFAULT_REPORT_HOURS
        hours = max(1, min(hours, MAX_REPORT_HOURS))

        cutoff = timezone.now() - timedelta(hours=hours)
        queryset = Post.objects.filter(
            city__iexact=city, created_at__gte=cutoff
        ).order_by('-created_at')
        if district:
            queryset = queryset.filter(district__iexact=district)

        posts = list(queryset)
        clusters, isolated = cluster_posts(posts)
        summary, source = generate_ai_summary(city, district, clusters, isolated, question)

        return Response({
            'city': city,
            'district': district,
            'hours': hours,
            'question': question,
            'total_reports': len(posts),
            'clusters_count': len(clusters),
            'isolated_count': len(isolated),
            'summary_source': source,
            'summary': summary,
            'clusters': clusters,
            'isolated': PostSerializer(isolated, many=True).data,
        })
