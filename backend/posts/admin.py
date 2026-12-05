from django.contrib import admin

from .models import Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('city', 'district', 'category', 'description', 'created_at')
    list_filter = ('category', 'city')
    search_fields = ('city', 'district', 'description')
