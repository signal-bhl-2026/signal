"""API views for posts."""
from datetime import timedelta
import uuid

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from locations.models import Area, City
from locations.utils import CITY_SEARCH_ALIASES, normalize_text

from .models import Post
from .serializers import PostSerializer
from .services.ai_report import MAX_QUESTION_LEN, cluster_posts, generate_ai_summary

DEFAULT_REPORT_HOURS = 24
MAX_REPORT_HOURS = 24 * 7
MAX_SYNC_BATCH_SIZE = 100
VALID_CATEGORIES = set(Post.Category.values)


class AIReportRateThrottle(AnonRateThrottle):
    """Limit unauthenticated AI report requests to protect Groq API quota."""

    scope = 'ai_report'

    def get_rate(self):
        return '30/minute'


def _parse_hours(raw_value, *, required_default=None):
    """Parse and validate an `hours` query parameter (integer in 1..MAX_REPORT_HOURS)."""
    if raw_value is None or str(raw_value).strip() == '':
        return required_default
    try:
        hours = int(str(raw_value).strip())
    except (TypeError, ValueError):
        raise ValidationError(
            {'hours': f'Must be an integer between 1 and {MAX_REPORT_HOURS}.'}
        )
    if hours < 1 or hours > MAX_REPORT_HOURS:
        raise ValidationError(
            {'hours': f'Must be an integer between 1 and {MAX_REPORT_HOURS}.'}
        )
    return hours


def _format_serializer_errors(errors) -> str:
    """Flatten DRF serializer error dict into a concise human-readable string."""
    parts = []
    if isinstance(errors, dict):
        for field, messages in errors.items():
            if isinstance(messages, list):
                text = '; '.join(str(m) for m in messages)
            else:
                text = str(messages)
            if field == 'non_field_errors':
                parts.append(text)
            else:
                parts.append(f'{field}: {text}')
    elif isinstance(errors, list):
        parts.extend(str(m) for m in errors)
    else:
        parts.append(str(errors))
    return ' | '.join(parts)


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

        hours = _parse_hours(params.get('hours'), required_default=None)
        if hours is not None:
            cutoff = timezone.now() - timedelta(hours=hours)
            queryset = queryset.filter(created_at__gte=cutoff)

        return queryset


class PostSyncView(APIView):
    """POST /api/posts/sync/

    Synchronizes a batch of offline-created posts independently.
    - Existing UUIDs are treated as already synced (idempotent, no duplicates).
    - Valid new posts are saved with their client-supplied UUID and optional created_at.
    - Invalid posts are reported in `failed` without aborting the rest of the batch.
    """

    def post(self, request):
        posts_data = request.data.get('posts') if isinstance(request.data, dict) else None
        if not isinstance(posts_data, list):
            return Response(
                {'posts': 'This field is required and must be a list.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(posts_data) > MAX_SYNC_BATCH_SIZE:
            return Response(
                {'posts': f'Batch size cannot exceed {MAX_SYNC_BATCH_SIZE} posts.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        candidate_uuids = []
        for item in posts_data:
            if isinstance(item, dict) and item.get('id'):
                try:
                    candidate_uuids.append(uuid.UUID(str(item['id'])))
                except (ValueError, TypeError, AttributeError):
                    pass

        existing_ids = set(
            Post.objects.filter(id__in=candidate_uuids).values_list('id', flat=True)
        ) if candidate_uuids else set()

        synced = []
        failed = []

        for item in posts_data:
            if not isinstance(item, dict):
                failed.append({'id': None, 'error': 'Each post must be a JSON object.'})
                continue

            raw_id = item.get('id')
            if not raw_id:
                failed.append({'id': raw_id, 'error': 'A valid UUID is required.'})
                continue

            try:
                post_uuid = uuid.UUID(str(raw_id))
            except (ValueError, TypeError, AttributeError):
                failed.append({'id': str(raw_id), 'error': 'Invalid UUID format.'})
                continue

            post_id_str = str(post_uuid)

            if post_uuid in existing_ids:
                synced.append(post_id_str)
                continue

            serializer = PostSerializer(data=item)
            if not serializer.is_valid():
                failed.append(
                    {
                        'id': post_id_str,
                        'error': _format_serializer_errors(serializer.errors),
                    }
                )
                continue

            try:
                with transaction.atomic():
                    serializer.save()
                existing_ids.add(post_uuid)
                synced.append(post_id_str)
            except IntegrityError:
                # Concurrent sync of the same UUID: treat as already synced.
                if Post.objects.filter(id=post_uuid).exists():
                    synced.append(post_id_str)
                else:
                    failed.append({'id': post_id_str, 'error': 'Database integrity error.'})

        return Response({'synced': synced, 'failed': failed}, status=status.HTTP_200_OK)


class AIReportView(APIView):
    """
    GET /api/ai-report/?city_id=123&area_id=456&category=heating&hours=24&question=...

    Preferred parameters:
      city_id   required (unless backward-compatible `city` name is provided)
      area_id   optional; must belong to the selected city
      category  optional; one of Post.Category values (omit for all categories)
      hours     optional; integer 1..168, default 24
      question  optional; free-text question for the AI (max 500 chars)

    Backward-compatible parameters:
      city      optional city name (case- and accent-insensitive) when `city_id` is omitted
      area / district  optional area name within the selected city when `area_id` is omitted
    """

    throttle_classes = [AIReportRateThrottle]

    def _resolve_city(self, params) -> City:
        raw_city_id = params.get('city_id', '').strip()
        raw_city = params.get('city', '').strip()

        if raw_city_id:
            try:
                city_id = int(raw_city_id)
            except ValueError:
                raise ValidationError({'city_id': 'Must be a valid integer.'})
            city_obj = City.objects.filter(id=city_id).first()
            if city_obj is None:
                raise ValidationError({'city_id': 'City not found.'})
            return city_obj

        if raw_city:
            norm_city = normalize_text(raw_city)
            norm_city = CITY_SEARCH_ALIASES.get(norm_city, norm_city)
            city_obj = City.objects.filter(normalized_name=norm_city).first()
            if city_obj is None:
                raise ValidationError({'city': 'City not found.'})
            return city_obj

        raise ValidationError({'city_id': 'Either city_id or city is required.'})

    def _resolve_area(self, params, city_obj: City) -> Area | None:
        raw_area_id = params.get('area_id', '').strip()
        raw_area = (params.get('area') or params.get('district') or '').strip()

        if raw_area_id:
            try:
                area_id = int(raw_area_id)
            except ValueError:
                raise ValidationError({'area_id': 'Must be a valid integer.'})
            area_obj = Area.objects.filter(id=area_id).first()
            if area_obj is None:
                raise ValidationError({'area_id': 'Area not found.'})
            if area_obj.city_id != city_obj.id:
                raise ValidationError(
                    {'area_id': 'Selected area does not belong to the selected city.'}
                )
            return area_obj

        if raw_area:
            norm_area = normalize_text(raw_area)
            area_obj = Area.objects.filter(
                city=city_obj, normalized_name=norm_area
            ).first()
            if area_obj is None:
                raise ValidationError(
                    {'area': 'Area not found in the selected city.'}
                )
            return area_obj

        return None

    def get(self, request):
        params = request.query_params
        city_obj = self._resolve_city(params)
        area_obj = self._resolve_area(params, city_obj)

        raw_category = params.get('category', '').strip().lower()
        category = raw_category or None
        if category is not None and category not in VALID_CATEGORIES:
            raise ValidationError(
                {
                    'category': (
                        f"Invalid category. Must be one of: "
                        f"{', '.join(sorted(VALID_CATEGORIES))}."
                    )
                }
            )

        hours = _parse_hours(params.get('hours'), required_default=DEFAULT_REPORT_HOURS)

        raw_question = params.get('question', '').strip()
        if len(raw_question) > MAX_QUESTION_LEN:
            raise ValidationError(
                {'question': f'Question cannot exceed {MAX_QUESTION_LEN} characters.'}
            )
        question = raw_question or None

        cutoff = timezone.now() - timedelta(hours=hours)
        queryset = Post.objects.select_related('city', 'area').filter(
            city=city_obj,
            created_at__gte=cutoff,
        )
        if area_obj is not None:
            queryset = queryset.filter(area=area_obj)
        if category is not None:
            queryset = queryset.filter(category=category)

        posts = list(queryset.order_by('-created_at'))
        area_name = area_obj.name if area_obj is not None else None
        clusters, isolated = cluster_posts(posts)
        summary, source = generate_ai_summary(
            city_obj.name, area_name, clusters, isolated, question
        )

        return Response({
            'city_id': city_obj.id,
            'city': city_obj.name,
            'area_id': area_obj.id if area_obj is not None else None,
            'area': area_name,
            'district': area_name,
            'category': category,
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
