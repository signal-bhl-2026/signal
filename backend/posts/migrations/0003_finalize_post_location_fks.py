"""Finalize Post.city and Post.district ForeignKeys after data migration."""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0001_initial'),
        ('posts', '0002_post_location_fks'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='post',
            name='city',
        ),
        migrations.RemoveField(
            model_name='post',
            name='district',
        ),
        migrations.RenameField(
            model_name='post',
            old_name='city_ref',
            new_name='city',
        ),
        migrations.RenameField(
            model_name='post',
            old_name='district_ref',
            new_name='district',
        ),
        migrations.AlterField(
            model_name='post',
            name='city',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='posts',
                to='locations.city',
            ),
        ),
    ]
