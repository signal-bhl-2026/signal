from django.contrib import admin

from .models import Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('city', 'area', 'category', 'description', 'created_at')
    list_filter = ('category', 'city')
    search_fields = ('city__name', 'area__name', 'description')
    raw_id_fields = ('city', 'area')
