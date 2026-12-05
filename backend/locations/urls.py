"""URLs for the locations app (mounted under /api/locations/ in config/urls.py)."""
from django.urls import path

from .views import AreaAutocompleteView, AreaSuggestionView, CityAutocompleteView

urlpatterns = [
    path('cities/', CityAutocompleteView.as_view(), name='location-city-autocomplete'),
    path('areas/', AreaAutocompleteView.as_view(), name='location-area-autocomplete'),
    path('areas/suggest/', AreaSuggestionView.as_view(), name='location-area-suggest'),
]
