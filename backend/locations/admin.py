from django.contrib import admin

from .models import Area, City


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ('name', 'voivodeship', 'teryt_id')
    list_filter = ('voivodeship',)
    search_fields = ('name', 'normalized_name', 'teryt_id')


@admin.register(Area)
class AreaAdmin(admin.ModelAdmin):
    list_display = ('name', 'city', 'source', 'source_id', 'is_verified')
    list_filter = ('source', 'is_verified', 'city__voivodeship')
    search_fields = ('name', 'normalized_name', 'city__name', 'source_id')
    raw_id_fields = ('city',)
