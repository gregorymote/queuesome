"""Bounded transitions shared by the worker and host. All deadlines use server time."""
import random
from collections import Counter
from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, F
from django.utils import timezone

from utils.util_party import playback_seconds
from utils.util_user import pick_points

from . import spotify
from .models import Play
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
    picks = list(turn.songs.filter(selected=True))
    counts = Counter(song.track_id for song in picks)
    unique = list({song.track_id: song for song in picks}.values())
    random.shuffle(unique)
    start = now
    for index, song in enumerate(unique):
        count = counts[song.track_id]
        seconds = 15 if turn.event.sample else 60
        duration = playback_seconds(song.duration_ms or None, seconds, count > 1,
                                    budget=seconds * count)
        end = start + timedelta(seconds=duration)
        turn.plays.create(position=index, track_id=song.track_id, title=song.title,
                          artist=song.artist, art=song.art, starts_at=start,
                          ends_at=end, twosome=count > 1)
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
            if last:
                spotify.stop(event, last.track_id)
        event.ended = True
        event.token_info = None
        event.next_tick_at = None
        event.playback_error = ''
        event.save(update_fields=['ended', 'token_info', 'next_tick_at', 'playback_error'])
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
                pending.update(starts_at=F('starts_at') + delay, ends_at=F('ends_at') + delay)
                turn.deadline += delay
                turn.save(update_fields=['deadline'])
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
    context = {'turn': turn, 'ended': event.ended}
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
