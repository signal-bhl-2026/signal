"""Serializers: convert Post objects to/from JSON and validate input."""
from rest_framework import serializers

from locations.models import Area, City

from .models import Post


class PostSerializer(serializers.ModelSerializer):
    """Reads and writes posts using predefined City and Area IDs.

    - `id`: optional on create (server generates one if missing), must be unique.
    - `city_id`: required ID of an existing City.
    - `area_id`: optional/nullable ID of an existing Area belonging to `city_id`.
    - `city` / `area`: read-only display names returned in responses.
    - `category`: must be one of Post.Category values.
    - `description`: required, max 300 chars, cannot be blank/whitespace.
    - `created_at`: read-only, set by the server.
    """

    city_id = serializers.PrimaryKeyRelatedField(
        queryset=City.objects.all(),
        source='city',
    )
    area_id = serializers.PrimaryKeyRelatedField(
        queryset=Area.objects.all(),
        source='area',
        required=False,
        allow_null=True,
    )
    city = serializers.CharField(source='city.name', read_only=True)
    area = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = [
            'id',
            'city_id',
            'city',
            'area_id',
            'area',
            'category',
            'description',
            'created_at',
        ]
        read_only_fields = ['city', 'area']
        extra_kwargs = {
            'id': {'required': False},
            'created_at': {'required': False},
        }

    def get_area(self, obj):
        return obj.area.name if obj.area_id else None

    def validate_description(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError('Description cannot be empty.')
        return value.strip()

    def validate(self, attrs):
        city = attrs.get('city')
        area = attrs.get('area')
        if area is not None and city is not None and area.city_id != city.id:
            raise serializers.ValidationError(
                {'area_id': 'Selected area does not belong to the selected city.'}
            )
        return attrs
