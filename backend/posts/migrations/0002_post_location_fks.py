"""Migrate Post.city and Post.district from free-text CharFields to City/District FKs
while preserving any existing Post rows.
"""
import django.db.models.deletion
from django.db import migrations, models

from locations.utils import CITY_SEARCH_ALIASES, normalize_text


def migrate_post_locations_forward(apps, schema_editor):
    Post = apps.get_model('posts', 'Post')
    City = apps.get_model('locations', 'City')
    District = apps.get_model('locations', 'District')

    for post in Post.objects.all().iterator():
        raw_city = (post.city or '').strip() or 'Unknown'
        norm_city = normalize_text(raw_city)
        norm_city = CITY_SEARCH_ALIASES.get(norm_city, norm_city)

        city_obj = City.objects.filter(normalized_name=norm_city).first()
        if city_obj is None:
            display_name = 'Warszawa' if norm_city == 'warszawa' else raw_city
            city_obj, _ = City.objects.get_or_create(
                teryt_id=f'L-C-{norm_city[:16]}',
                defaults={
                    'name': display_name,
                    'voivodeship': '',
                    'normalized_name': norm_city,
                },
            )

        district_obj = None
        raw_district = (post.district or '').strip()
        if raw_district:
            norm_district = normalize_text(raw_district)
            district_obj = District.objects.filter(
                city=city_obj,
                normalized_name=norm_district,
            ).first()
            if district_obj is None:
                district_obj, _ = District.objects.get_or_create(
                    teryt_id=f'L-D-{city_obj.id}-{norm_district[:10]}'[:20],
                    defaults={
                        'name': raw_district,
                        'city': city_obj,
                        'normalized_name': norm_district,
                    },
                )

        post.city_ref = city_obj
        post.district_ref = district_obj
        post.save(update_fields=['city_ref', 'district_ref'])


def migrate_post_locations_backward(apps, schema_editor):
    Post = apps.get_model('posts', 'Post')
    for post in Post.objects.select_related('city_ref', 'district_ref').iterator():
        post.city = post.city_ref.name if post.city_ref_id else ''
        post.district = post.district_ref.name if post.district_ref_id else ''
        post.save(update_fields=['city', 'district'])


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0001_initial'),
        ('posts', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='post',
            name='city_ref',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='posts',
                to='locations.city',
            ),
        ),
        migrations.AddField(
            model_name='post',
            name='district_ref',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='posts',
                to='locations.district',
            ),
        ),
        migrations.RunPython(
            migrate_post_locations_forward,
            migrate_post_locations_backward,
        ),
    ]
