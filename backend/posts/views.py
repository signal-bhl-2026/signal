"""API views for posts."""
import uuid

from django.db import IntegrityError, transaction
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from locations.utils import CITY_SEARCH_ALIASES, normalize_text

from .models import Post
from .serializers import PostSerializer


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

            if Post.objects.filter(id=post_uuid).exists():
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
                synced.append(post_id_str)
            except IntegrityError:
                # Concurrent sync of the same UUID: treat as already synced.
                if Post.objects.filter(id=post_uuid).exists():
                    synced.append(post_id_str)
                else:
                    failed.append({'id': post_id_str, 'error': 'Database integrity error.'})

        return Response({'synced': synced, 'failed': failed}, status=status.HTTP_200_OK)
