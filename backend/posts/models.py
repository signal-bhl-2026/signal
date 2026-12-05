"""Data model for SIGNAL: a single Post (a short community report)."""
import uuid

from django.db import models


class Post(models.Model):
    """A short report about a problem in a city/district.

    `id` defaults to a random UUID but stays editable so clients can send
    their own (for offline sync). Default ordering is newest first.
    """

    class Category(models.TextChoices):
        """Allowed report categories (stored as the lowercase value)."""

        HEATING = 'heating', 'Heating'
        ELECTRICITY = 'electricity', 'Electricity'
        WATER = 'water', 'Water'
        TRANSPORT = 'transport', 'Transport'
        WEATHER = 'weather', 'Weather'
        SAFETY = 'safety', 'Safety'
        OTHER = 'other', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=True)
    city = models.CharField(max_length=100)
    district = models.CharField(max_length=100)
    category = models.CharField(max_length=30, choices=Category.choices)
    description = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'[{self.category}] {self.city}/{self.district}: {self.description[:40]}'
