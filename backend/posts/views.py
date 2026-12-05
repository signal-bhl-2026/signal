"""API views for posts. See backend/README.md for full endpoint docs."""
from datetime import timedelta

from django.utils import timezone
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Post
from .serializers import PostSerializer
from .services.ai_report import cluster_posts, generate_ai_summary

DEFAULT_REPORT_HOURS = 24
MAX_REPORT_HOURS = 24 * 7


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
