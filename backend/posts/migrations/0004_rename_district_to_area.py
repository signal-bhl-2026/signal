"""Rename Post.district -> Post.area pointing to locations.Area."""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0002_rename_district_to_area'),
        ('posts', '0003_finalize_post_location_fks'),
    ]

    operations = [
        migrations.RenameField(
            model_name='post',
            old_name='district',
            new_name='area',
        ),
        migrations.AlterField(
            model_name='post',
            name='area',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='posts',
                to='locations.area',
            ),
        ),
    ]
