import uuid

from django.db import models
from django.utils import timezone
from utils.emoji import team_emoji
from utils.encrypted_fields import EncryptedTokenField


class Event(models.Model):
    round_count = models.PositiveSmallIntegerField(default=2, db_default=2)
    next_tick_at = models.DateTimeField(null=True, db_index=True)
    song_seconds = models.PositiveSmallIntegerField(default=60, db_default=60)
    opening_vibe_minutes = models.PositiveSmallIntegerField(default=5, db_default=5)
    opening_song_minutes = models.PositiveSmallIntegerField(default=10, db_default=10)
    playlist_uri = models.CharField(max_length=80, blank=True, default='', db_default='')
    playlist_playing = models.BooleanField(default=False, db_default=False)
    # When the playlist should take over from the last song, unless a round starts first.
    gap_music_at = models.DateTimeField(null=True)
    playback_error = models.CharField(max_length=255, blank=True, db_default='')
    sample = models.BooleanField(default=False)
    token_info = EncryptedTokenField(null=True)
    device_id = models.CharField(max_length=255, blank=True)
    device_name = models.CharField(max_length=255, blank=True)
    ended = models.BooleanField(default=False)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    display_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    host_id = models.UUIDField(editable=False)
    name = models.CharField(max_length=60)


class Round(models.Model):
    cycle = models.PositiveSmallIntegerField(default=1, db_default=1)
    deadline = models.DateTimeField(null=True)
    # Selection opened while earlier rounds still had music to play.
    paced = models.BooleanField(default=False, db_default=False)
    phase = models.CharField(max_length=16, default="vibe")
    event = models.ForeignKey(Event, related_name='rounds', on_delete=models.CASCADE)
    position = models.PositiveSmallIntegerField()
    chooser = models.ForeignKey('Team', null=True, on_delete=models.PROTECT)
    category = models.CharField(max_length=120, blank=True)
    choices = models.ManyToManyField('party.Library', related_name='+')
    proposals = models.ManyToManyField('party.Library', related_name='+')
    eligible_teams = models.ManyToManyField("Team", related_name="+")

    class Meta:
        ordering = ['position']
        constraints = [
            models.UniqueConstraint(fields=['event', 'position'], name='live_round_position'),
        ]


class Team(models.Model):
    event = models.ForeignKey(Event, related_name='teams', on_delete=models.CASCADE)
    code = models.CharField(max_length=4, unique=True)
    name = models.CharField(max_length=35, blank=True)
    label = models.CharField(max_length=40, blank=True, db_default='')
    emoji = models.CharField(max_length=8, default=team_emoji, db_default='🎵')
    closed = models.BooleanField(default=False, db_default=False)


class Member(models.Model):
    event = models.ForeignKey(Event, related_name='members', on_delete=models.CASCADE)
    team = models.ForeignKey(Team, related_name='members', on_delete=models.CASCADE)
    guest_id = models.UUIDField()
    name = models.CharField(max_length=35)
    is_captain = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['event', 'guest_id'], name='live_one_team_per_guest'),
            models.UniqueConstraint(
                fields=['team'], condition=models.Q(is_captain=True), name='live_one_captain',
            ),
        ]


class Nomination(models.Model):
    round = models.ForeignKey(Round, related_name='nominations', on_delete=models.CASCADE)
    member = models.ForeignKey(Member, on_delete=models.CASCADE)
    category = models.ForeignKey('party.Library', on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['round', 'member'], name='live_one_nomination_per_member'),
        ]


class SongProposal(models.Model):
    art = models.URLField(max_length=500, blank=True)
    duration_ms = models.PositiveIntegerField(null=True)
    round = models.ForeignKey(Round, related_name='songs', on_delete=models.CASCADE)
    team = models.ForeignKey(Team, related_name='songs', on_delete=models.CASCADE)
    proposed_by = models.ForeignKey(Member, on_delete=models.PROTECT)
    track_id = models.CharField(max_length=128)
    title = models.CharField(max_length=255)
    artist = models.CharField(max_length=255)
    selected = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['round', 'team', 'track_id'], name='live_unique_proposal',
            ),
            models.UniqueConstraint(
                fields=['round', 'team'], condition=models.Q(selected=True),
                name='live_one_pick_per_team',
            ),
        ]


class Play(models.Model):
    commanded = models.BooleanField(default=False)
    art = models.URLField(max_length=500, blank=True)
    round = models.ForeignKey(Round, related_name='plays', on_delete=models.CASCADE)
    track_id = models.CharField(max_length=128)
    title = models.CharField(max_length=255)
    artist = models.CharField(max_length=255)
    position = models.PositiveSmallIntegerField()
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    twosome = models.BooleanField(default=False)
    likes = models.ManyToManyField(Member, related_name='+')
    duration_ms = models.PositiveIntegerField(null=True)
    reveal_at = models.DateTimeField(null=True)

    @property
    def revealed(self):
        """A Twosome stays a surprise until its extra time begins."""
        return self.twosome and (self.reveal_at is None or timezone.now() >= self.reveal_at)

    @property
    def shown_end(self):
        # A longer countdown would give the surprise away.
        if self.twosome and not self.revealed:
            return min(self.reveal_at, self.ends_at)
        return self.ends_at

    class Meta:
        ordering = ['position']
        constraints = [
            models.UniqueConstraint(fields=['round', 'track_id'], name='live_play_once'),
        ]
