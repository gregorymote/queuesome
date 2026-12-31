from dataclasses import asdict, replace
from datetime import timedelta

from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .playback import display_state

from utils.song_search import SampleCatalog, SpotifyCatalog, Track
from . import spotify

from .models import Event
from .vibes import current_round, selection_round, start_round

catalog = SampleCatalog()
# Picking can stay open for as long as several queued rounds take to play.
RESULT_AGE = timedelta(hours=2)


def search_tracks(member, turn, query):
    if member.event.sample:
        return catalog.search(query)
    if not query.strip():
        return []
    tracks = SpotifyCatalog(spotify.client(member.event)).search(query)
    # Signed results are short-lived and scoped to a single member and round.
    return [replace(track, track_id=signing.dumps(
        asdict(track), salt=f'live-track:{member.pk}:{turn.pk}',
    )) for track in tracks]


def resolve_track(member, turn, result):
    if member.event.sample:
        return catalog.resolve(result)
    if not result or len(result) > 6000:
        return None
    try:
        return Track(**signing.loads(
            result, max_age=RESULT_AGE, salt=f'live-track:{member.pk}:{turn.pk}',
        ))
    except signing.BadSignature:
        return None


def song_round(member, round_id):
    turn = selection_round(member.event)
    if (member.event.ended or not turn or turn.pk != round_id or turn.phase != 'songs'
            or (turn.deadline and timezone.now() >= turn.deadline)):
        raise PermissionDenied
    if not turn.eligible_teams.filter(pk=member.team_id).exists():
        raise PermissionDenied
    return turn


def song_context(member, turn):
    if not turn.eligible_teams.filter(pk=member.team_id).exists():
        return {'waiting': True}
    songs = list(turn.songs.filter(team_id=member.team_id).order_by('pk'))
    selected = next((song for song in songs if song.selected), None)
    own = next((song for song in songs if song.proposed_by_id == member.pk), None)
    return {'pick': selected, 'songs': [] if selected else songs, 'own_song': own}


@transaction.atomic
def submit_song(member, round_id, action, track_id):
    # Serialize proposal and final-pick changes. Never call a remote API here.
    member.event = Event.objects.select_for_update().get(pk=member.event_id)
    turn = song_round(member, round_id)
    songs = turn.songs.filter(team_id=member.team_id)
    if action == 'lock' and not member.is_captain:
        raise PermissionDenied
    if songs.filter(selected=True).exists():
        return turn
    if action == 'propose':
        # The event lock serializes simultaneous requests, including retries
        # from multiple tabs. Preserve historical rounds with multiple proposals.
        if songs.filter(proposed_by=member).exists():
            return turn
        track = resolve_track(member, turn, track_id)
        if not track:
            raise ValidationError('Choose a song from your search results.')
        if songs.filter(track_id=track.track_id).exists():
            raise ValidationError('Your team already proposed this song. Choose another.')
        songs.create(
            round=turn, team_id=member.team_id, track_id=track.track_id,
            title=track.title, artist=track.artist, proposed_by=member,
            art=track.art, duration_ms=track.duration_ms,
        )
    elif action == 'lock' and songs.filter(track_id=track_id).update(selected=True):
        # Finalize selection under the event lock and wake a sleeping schedule.
        if turn.songs.filter(selected=True).count() == turn.eligible_teams.count():
            turn.phase = 'ready'
            turn.deadline = None
            turn.save(update_fields=['phase', 'deadline'])
            start_round(member.event, previous=turn)
            if member.event.next_tick_at and not member.event.playback_error:
                Event.objects.filter(pk=member.event_id).update(next_tick_at=timezone.now())
    else:
        raise ValidationError('Choose a song your team proposed.')
    return turn


def audience_context(event):
    turn = current_round(event)
    context = display_state(event, turn)
    turn = context.get('upcoming') or turn
    if turn and turn.category:
        context.update(
            submitted=turn.songs.filter(selected=True).count(),
            total=turn.eligible_teams.count(),
        )
    return context
