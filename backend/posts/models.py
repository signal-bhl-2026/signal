"""Data model for SIGNAL: a single Post (a short community report)."""
import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from locations.models import Area, City


class Post(models.Model):
    """A short report about a problem in a Polish city and optional area.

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
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name='posts')
    area = models.ForeignKey(
        Area,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='posts',
    )
    category = models.CharField(max_length=30, choices=Category.choices)
    description = models.CharField(max_length=300)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['city', '-created_at']),
        ]

    def clean(self):
        super().clean()
        if self.area_id and self.city_id and self.area.city_id != self.city_id:
            raise ValidationError(
                {'area': 'Selected area does not belong to the selected city.'}
            )

    def __str__(self):
        location = f'{self.city.name}/{self.area.name}' if self.area_id else self.city.name
        return f'[{self.category}] {location}: {self.description[:40]}'
