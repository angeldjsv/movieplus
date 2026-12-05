from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('pages', '0013_tmdb_batch_import')]

    operations = [
        migrations.AddField(
            model_name='tmdbimportjob', name='quantity',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
    ]
