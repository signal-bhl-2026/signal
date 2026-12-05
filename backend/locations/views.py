"""Autocomplete and suggestion API views for Polish cities and local areas."""
from difflib import SequenceMatcher

from django.db.models import Case, IntegerField, Q, Value, When
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Area, City
from .serializers import AreaSerializer, AreaSuggestionSerializer, CitySerializer
from .utils import CITY_SEARCH_ALIASES, normalize_text

DEFAULT_CITY_LIMIT = 20
MAX_CITY_LIMIT = 50
DEFAULT_AREA_LIMIT = 20
MAX_AREA_LIMIT = 50

FUZZY_AUTOCOMPLETE_THRESHOLD = 0.65
FUZZY_DUPLICATE_THRESHOLD = 0.78


def _parse_limit(raw_value, default: int, maximum: int) -> int:
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return default
    return max(1, min(value, maximum))


def _fuzzy_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


class CityAutocompleteView(generics.ListAPIView):
    """GET /api/locations/cities/?search=Gdan

    Returns matching Polish cities (case- and accent-insensitive),
    prioritizing prefix matches over substring matches.
    Returns an empty list when `search` is empty.
    """

    serializer_class = CitySerializer

    def get_queryset(self):
        raw_search = self.request.query_params.get('search', '')
        normalized = normalize_text(raw_search)
        if not normalized:
            return City.objects.none()

        alias = CITY_SEARCH_ALIASES.get(normalized)
        query = Q(normalized_name__contains=normalized)
        prefix_query = Q(normalized_name__startswith=normalized)
        if alias:
            query |= Q(normalized_name__contains=alias)
            prefix_query |= Q(normalized_name__startswith=alias)

        limit = _parse_limit(
            self.request.query_params.get('limit'),
            DEFAULT_CITY_LIMIT,
            MAX_CITY_LIMIT,
        )

        return (
            City.objects.filter(query)
            .annotate(
                match_rank=Case(
                    When(prefix_query, then=Value(0)),
                    default=Value(1),
                    output_field=IntegerField(),
                )
            )
            .order_by('match_rank', 'name', 'voivodeship')[:limit]
        )


class AreaAutocompleteView(APIView):
    """GET /api/locations/areas/?city_id=123&search=Wrze

    Returns verified areas belonging to `city_id`.
    Supports partial, case-insensitive, accent-insensitive, and fuzzy matching.
    """

    def get(self, request):
        raw_city_id = request.query_params.get('city_id', '').strip()
        if not raw_city_id:
            raise ValidationError({'city_id': 'This query parameter is required.'})
        try:
            city_id = int(raw_city_id)
        except ValueError:
            raise ValidationError({'city_id': 'Must be a valid integer.'})

        limit = _parse_limit(
            request.query_params.get('limit'),
            DEFAULT_AREA_LIMIT,
            MAX_AREA_LIMIT,
        )

        base_qs = Area.objects.filter(city_id=city_id, is_verified=True)
        raw_search = request.query_params.get('search', '')
        normalized = normalize_text(raw_search)

        if not normalized:
            areas = list(base_qs.order_by('name')[:limit])
            return Response(AreaSerializer(areas, many=True).data)

        # Rank all verified areas for this city:
        # 0 = prefix match, 1 = substring match, 2 = fuzzy match (similarity >= threshold).
        scored = []
        for area in base_qs.only('id', 'name', 'normalized_name', 'city_id', 'source', 'is_verified'):
            norm_area = area.normalized_name
            if norm_area.startswith(normalized):
                scored.append((0, -1.0, area.name, area))
            elif normalized in norm_area:
                scored.append((1, -0.9, area.name, area))
            else:
                ratio = _fuzzy_similarity(normalized, norm_area)
                if ratio >= FUZZY_AUTOCOMPLETE_THRESHOLD:
                    scored.append((2, -ratio, area.name, area))

        scored.sort(key=lambda item: (item[0], item[1], item[2]))
        results = [item[3] for item in scored[:limit]]
        return Response(AreaSerializer(results, many=True).data)


class AreaSuggestionView(APIView):
    """POST /api/locations/areas/suggest/

    Allows users to suggest a missing area for a city without automatically
    creating a verified area. Rejects suggestions that match or closely resemble
    an existing area in that city to prevent typo duplicates.
    """

    def post(self, request):
        serializer = AreaSuggestionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        city = serializer.validated_data['city']
        name = serializer.validated_data['name']
        normalized = normalize_text(name)

        similar = []
        for area in Area.objects.filter(city=city).only(
            'id', 'name', 'normalized_name', 'city_id', 'source', 'is_verified'
        ):
            if (
                area.normalized_name == normalized
                or _fuzzy_similarity(normalized, area.normalized_name) >= FUZZY_DUPLICATE_THRESHOLD
            ):
                similar.append(area)

        if similar:
            return Response(
                {
                    'detail': 'A similar area already exists for this city.',
                    'similar_areas': AreaSerializer(similar[:5], many=True).data,
                },
                status=status.HTTP_409_CONFLICT,
            )

        area = Area.objects.create(
            city=city,
            name=name,
            source=Area.Source.USER,
            source_id='',
            is_verified=False,
        )
        return Response(AreaSerializer(area).data, status=status.HTTP_201_CREATED)
