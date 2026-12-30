from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('live', '0010_nomination')]
    operations = [
        migrations.AddField('round', 'cycle', models.PositiveSmallIntegerField(default=1, db_default=1)),
        migrations.AddField('event', 'round_count', models.PositiveSmallIntegerField(default=2, db_default=2)),
        migrations.AddField('event', 'next_tick_at', models.DateTimeField(null=True, db_index=True)),
        migrations.AddField('event', 'playback_error', models.CharField(max_length=255, blank=True, db_default='')),
    ]
