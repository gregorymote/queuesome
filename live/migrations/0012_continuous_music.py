from django.db import migrations, models


class Migration(migrations.Migration):
    # Every column has a database default so earlier Live code keeps working.
    dependencies = [('live', '0011_live_clock')]
    operations = [
        migrations.AddField('event', 'song_seconds', models.PositiveSmallIntegerField(default=60, db_default=60)),
        migrations.AddField('event', 'opening_vibe_minutes', models.PositiveSmallIntegerField(default=5, db_default=5)),
        migrations.AddField('event', 'opening_song_minutes', models.PositiveSmallIntegerField(default=10, db_default=10)),
        migrations.AddField('event', 'playlist_uri', models.CharField(max_length=80, blank=True, default='', db_default='')),
        migrations.AddField('event', 'playlist_playing', models.BooleanField(default=False, db_default=False)),
        migrations.AddField('event', 'gap_music_at', models.DateTimeField(null=True)),
        migrations.AddField('round', 'paced', models.BooleanField(default=False, db_default=False)),
        migrations.AddField('play', 'duration_ms', models.PositiveIntegerField(null=True)),
        migrations.AddField('play', 'reveal_at', models.DateTimeField(null=True)),
    ]
