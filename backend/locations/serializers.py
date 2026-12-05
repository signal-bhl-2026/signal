"""Serializers for location autocomplete and area suggestion endpoints."""
from rest_framework import serializers

from .models import Area, City


class CitySerializer(serializers.ModelSerializer):
    class Meta:
        model = City
        fields = ['id', 'name', 'voivodeship']


class AreaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Area
        fields = ['id', 'name', 'city_id', 'source', 'is_verified']


class AreaSuggestionSerializer(serializers.Serializer):
    city_id = serializers.PrimaryKeyRelatedField(queryset=City.objects.all(), source='city')
    name = serializers.CharField(max_length=120)

    def validate_name(self, value):
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError('Area name must be at least 2 characters.')
        return cleaned
