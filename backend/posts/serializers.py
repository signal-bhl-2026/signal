"""Serializers: convert Post objects to/from JSON and validate input."""
from rest_framework import serializers

from .models import Post


class PostSerializer(serializers.ModelSerializer):
    """Reads and writes posts.

    - `id`: optional on create (server generates one if missing), must be unique.
    - `created_at`: read-only, set by the server.
    - `category`: must be one of Post.Category values.
    - `description`: required, max 300 chars, cannot be blank/whitespace.
    """

    class Meta:
        model = Post
        fields = ['id', 'city', 'district', 'category', 'description', 'created_at']
        read_only_fields = ['created_at']
        extra_kwargs = {
            # Optional client-generated UUID (for future offline sync).
            # If omitted, the server generates one.
            'id': {'required': False},
        }

    def validate_description(self, value):
        # DRF already trims whitespace and rejects blank strings;
        # this is an explicit safeguard.
        if not value or not value.strip():
            raise serializers.ValidationError('Description cannot be empty.')
        return value.strip()
