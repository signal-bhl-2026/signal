"""Rename District -> Area, add source/source_id/is_verified, and enforce uniqueness per city."""
import django.db.models.deletion
from django.db import migrations, models


def copy_teryt_id_to_source_id(apps, schema_editor):
    Area = apps.get_model('locations', 'Area')
    for area in Area.objects.all().iterator():
        area.source = 'teryt'
        area.source_id = area.teryt_id or ''
        area.is_verified = True
        area.save(update_fields=['source', 'source_id', 'is_verified'])


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0001_initial'),
        ('posts', '0003_finalize_post_location_fks'),
    ]

    operations = [
        migrations.RenameModel(
            old_name='District',
            new_name='Area',
        ),
        migrations.RemoveIndex(
            model_name='area',
            name='locations_d_city_id_5d1e5b_idx',
        ) if False else migrations.RunPython(migrations.RunPython.noop, migrations.RunPython.noop),
        migrations.AddField(
            model_name='area',
            name='source',
            field=models.CharField(
                choices=[
                    ('teryt', 'GUS TERYT'),
                    ('osm', 'OpenStreetMap'),
                    ('prng', 'PRNG'),
                    ('user', 'User Suggestion'),
                ],
                default='teryt',
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='area',
            name='source_id',
            field=models.CharField(blank=True, default='', max_length=64),
        ),
        migrations.AddField(
            model_name='area',
            name='is_verified',
            field=models.BooleanField(db_index=True, default=True),
        ),
        migrations.RunPython(copy_teryt_id_to_source_id, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='area',
            name='teryt_id',
        ),
        migrations.AlterField(
            model_name='area',
            name='city',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='areas',
                to='locations.city',
            ),
        ),
        migrations.AddConstraint(
            model_name='area',
            constraint=models.UniqueConstraint(
                fields=('city', 'normalized_name'),
                name='unique_area_per_city_normalized_name',
            ),
        ),
        migrations.AddIndex(
            model_name='area',
            index=models.Index(fields=['city', 'is_verified'], name='locations_a_city_id_verif_idx'),
        ),
    ]
