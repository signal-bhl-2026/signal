"""Location models for Polish cities (GUS TERYT) and local areas (TERYT, OSM, PRNG, user)."""
from django.db import models

from .utils import normalize_text


class City(models.Model):
    """A Polish city imported from the GUS TERYT SIMC/TERC register."""

    name = models.CharField(max_length=120)
    teryt_id = models.CharField(max_length=20, unique=True)
    voivodeship = models.CharField(max_length=100, blank=True, default='')
    normalized_name = models.CharField(max_length=120, db_index=True, editable=False)

    class Meta:
        ordering = ['name', 'voivodeship']
        verbose_name_plural = 'cities'

    def save(self, *args, **kwargs):
        self.normalized_name = normalize_text(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        if self.voivodeship:
            return f'{self.name} ({self.voivodeship})'
        return self.name


class Area(models.Model):
    """A neighbourhood, quarter, suburb, or official district belonging to a Polish city.

    Tracks the data source (`teryt`, `osm`, `prng`, `user`) and verification status.
    Uniqueness on `(city, normalized_name)` prevents duplicate entries across sources
    or when OSM represents the same place as both a node and a boundary.
    """

    class Source(models.TextChoices):
        TERYT = 'teryt', 'GUS TERYT'
        OSM = 'osm', 'OpenStreetMap'
        PRNG = 'prng', 'PRNG'
        USER = 'user', 'User Suggestion'

    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='areas')
    name = models.CharField(max_length=120)
    normalized_name = models.CharField(max_length=120, db_index=True, editable=False)
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.TERYT)
    source_id = models.CharField(max_length=64, blank=True, default='')
    is_verified = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(
                fields=['city', 'normalized_name'],
                name='unique_area_per_city_normalized_name',
            ),
        ]
        indexes = [
            models.Index(fields=['city', 'normalized_name']),
            models.Index(fields=['city', 'is_verified']),
        ]

    def save(self, *args, **kwargs):
        self.normalized_name = normalize_text(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.name} ({self.city.name})'
