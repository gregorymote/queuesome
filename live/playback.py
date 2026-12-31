"""Bounded transitions shared by the worker and host. All deadlines use server time."""
import random
from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, F
from django.utils import timezone

from utils.util_user import pick_points

from . import spotify
from .models import Play
from .timing import FINAL_WINDOW, music_end, queue_plan
from .vibes import current_round, lock_category, offered, selection_round, start_round


def close_picks(turn):
    selected = set(turn.songs.filter(selected=True).values_list('team_id', flat=True))
    for team_id in turn.eligible_teams.values_list('pk', flat=True):
        if team_id not in selected:
            fallback = turn.songs.filter(team_id=team_id).order_by('?').first()
            if fallback:
                fallback.selected = True
                fallback.save(update_fields=['selected'])
    turn.phase = 'ready' if turn.songs.filter(selected=True).exists() else 'results'
    turn.deadline = None
    turn.save(update_fields=['phase', 'deadline'])


def prepare_queue(turn, now):
    plan = queue_plan(turn)
    random.shuffle(plan)
    start = now
    for index, (song, count, seconds) in enumerate(plan):
        end = start + timedelta(seconds=seconds)
        reveal = start + timedelta(seconds=turn.event.song_seconds) if count > 1 else None
        turn.plays.create(position=index, track_id=song.track_id, title=song.title,
                          artist=song.artist, art=song.art, starts_at=start,
                          ends_at=end, twosome=count > 1, reveal_at=reveal,
                          duration_ms=song.duration_ms)
        start = end
    turn.phase = 'playing'
    turn.deadline = start
    turn.save(update_fields=['phase', 'deadline'])


def playing(turn, now):
    if turn and turn.phase == 'playing':
        tracks = turn.plays.filter(starts_at__lte=now, ends_at__gt=now)
        if turn.event.next_tick_at and not turn.event.sample:
            tracks = tracks.filter(commanded=True)
        return tracks.first()


def advance(event, turn, action):
    """Caller locks the event. Replayed commands cannot start a second queue."""
    now = timezone.now()
    if action == 'end':
        if not event.sample:
            # The last track can still be audible during selection or results.
            last = Play.objects.filter(round__event=event, commanded=True).order_by('-starts_at').first()
            if event.playlist_playing:
                spotify.stop(event, event.playlist_uri)
            elif last:
                spotify.stop(event, last.track_id)
        event.ended = True
        event.token_info = None
        event.next_tick_at = None
        event.gap_music_at = None
        event.playlist_playing = False
        event.playback_error = ''
        event.save(update_fields=['ended', 'token_info', 'next_tick_at', 'playback_error',
                                  'gap_music_at', 'playlist_playing'])
        return
    # The newest round accepts picks independently of the oldest queued music.
    latest = selection_round(event)
    advance_selection(latest, now)
    if latest.phase in ('ready', 'results'):
        start_round(event, previous=latest)
    turn = current_round(event)
    if turn.phase == 'playing':
        if event.next_tick_at and not event.sample:
            # A late wakeup or Spotify outage must not consume an unheard pick.
            pending = turn.plays.filter(commanded=False)
            first = pending.order_by('position').first()
            if first and first.starts_at < now:
                delay = now - first.starts_at
                pending.update(starts_at=F('starts_at') + delay, ends_at=F('ends_at') + delay,
                               reveal_at=F('reveal_at') + delay)
                turn.deadline += delay
                turn.save(update_fields=['deadline'])
                follow_music(latest, now, delay)
        if now < turn.deadline:
            if not event.sample:
                sync_device(event, turn, now)
            return
        turn.phase = 'results'
        turn.deadline = None
        turn.save(update_fields=['phase', 'deadline'])
        if turn == latest:
            start_round(event, previous=turn)
        turn = current_round(event)
        if turn.phase in ('vibe', 'songs') and turn == latest:
            # The music caught up with an open selection.
            turn.deadline = min(turn.deadline or now + FINAL_WINDOW, now + FINAL_WINDOW)
            turn.save(update_fields=['deadline'])

    if turn.phase == 'ready' and action in ('tick', 'play'):
        # A failed first command must roll back the playback clock, but keep
        # the timeout choices so another attempt cannot redraw the picks.
        try:
            with transaction.atomic():
                prepare_queue(turn, now)
                if not event.sample:
                    sync_device(event, turn, now)
        except spotify.ERRORS as error:
            return error
        follow_music(selection_round(event), now)
    elif turn.phase not in ('ready', 'playing'):
        fill_gap(event, now)


def follow_music(turn, now, delay=timedelta(0)):
    """Keep picking open when the music it was timed against starts late."""
    if turn.paced and turn.phase in ('vibe', 'songs') and turn.deadline:
        turn.deadline = music_end(turn.event, now) if turn.phase == 'songs' else turn.deadline + delay
        turn.save(update_fields=['deadline'])


def advance_selection(turn, now):
    if turn.phase == 'vibe' and turn.deadline and turn.deadline <= now:
        choice = turn.proposals.order_by('?').first() or offered(turn).order_by('?').first()
        if choice:
            lock_category(turn, choice)
        else:
            close_picks(turn)
    if turn.phase == 'songs':
        if ((turn.deadline and turn.deadline <= now)
                or turn.songs.filter(selected=True).count() == turn.eligible_teams.count()):
            close_picks(turn)


def sync_device(event, turn, now):
    current = turn.plays.filter(starts_at__lte=now, ends_at__gt=now, commanded=False).first()
    if current:
        spotify.play(event, current.track_id)
        current.commanded = True
        current.save(update_fields=['commanded'])
        # Spotify keeps playing the song past its slot unless something replaces it.
        event.gap_music_at = max(current.ends_at, now + timedelta(milliseconds=current.duration_ms or 0))
        event.playlist_playing = False
        event.playback_error = ''
        event.save(update_fields=['gap_music_at', 'playlist_playing', 'playback_error'])


def fill_gap(event, now):
    """Hand over to the host's playlist once the last song has really finished."""
    if event.sample or not event.playlist_uri or not event.gap_music_at or now < event.gap_music_at:
        return
    try:
        spotify.play_playlist(event)
    except spotify.ERRORS as error:
        # Rounds must keep moving, so only the playlist waits for its retry.
        event.playback_error, delay = spotify.playback_failure(error, playlist=True)
        event.gap_music_at = now + timedelta(seconds=delay)
    else:
        event.playback_error = ''
        event.gap_music_at = None
        event.playlist_playing = True
    event.save(update_fields=['gap_music_at', 'playlist_playing', 'playback_error'])


def gap_music(event, turn):
    """What the room hears between rounds: 'playlist', 'last' song or nothing known."""
    if event.ended or not turn or turn.phase in ('ready', 'playing'):
        return None
    if event.playlist_playing:
        return 'playlist'
    if event.gap_music_at and not event.playback_error and timezone.now() < event.gap_music_at:
        return 'last'


def can_like(play, member):
    return not play.round.songs.filter(
        selected=True, track_id=play.track_id, team=member.team,
    ).exists()


def like(event, member, play_id, liked=True):
    play = playing(current_round(event), timezone.now())
    if event.ended or not play or play.pk != play_id or not can_like(play, member):
        raise PermissionDenied
    if liked:
        play.likes.add(member)
    else:
        play.likes.remove(member)


def results(event):
    scores = {team.pk: [team.name, 0] for team in event.teams.exclude(name='')}
    rounds = []
    for turn in event.rounds.filter(phase='results'):
        names = {}
        for pick in turn.songs.filter(selected=True):
            names.setdefault(pick.track_id, []).append(pick.team_id)
        songs = []
        for play in turn.plays.annotate(votes=Count('likes')).order_by('-votes', 'position'):
            ids = names[play.track_id]
            for team_id in ids:
                scores[team_id][1] += pick_points(play.twosome, play.votes)
            songs.append((play, ', '.join(scores[i][0] for i in ids)))
        rounds.append((turn, songs))
    totals = sorted((tuple(row) for row in scores.values()), key=lambda row: (-row[1], row[0]))
    return {'reveals': rounds, 'totals': totals}


def display_state(event, turn, member=None):
    context = {'turn': turn, 'ended': event.ended, 'gap': gap_music(event, turn)}
    if event.ended or (turn and turn.phase == 'results'):
        context.update(results(event))
    elif turn:
        if turn.phase in ('ready', 'playing'):
            upcoming = selection_round(event)
            if upcoming != turn:
                context['upcoming'] = upcoming
        current = playing(turn, timezone.now())
        context['playing'] = current
        if member and turn.position > 1 and turn.phase != 'playing':
            context.update(results(event))
        if current and member:
            context['can_like'] = can_like(current, member)
            context['liked'] = current.likes.filter(pk=member.pk).exists()
    return context
