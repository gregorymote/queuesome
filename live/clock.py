"""Persistent Live schedules. Only started parties have a due time."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import spotify
from .models import Event
from .playback import advance
from .vibes import current_round, selection_round


def next_deadline(event):
    turn = current_round(event)
    deadlines = [selection_round(event).deadline]
    if turn.phase == 'playing':
        # Wake at the next song boundary, even across a worker restart.
        deadlines.append(turn.plays.filter(ends_at__gt=timezone.now()).order_by(
            'ends_at').values_list('ends_at', flat=True).first() or turn.deadline)
    return min((value for value in deadlines if value), default=None)


@transaction.atomic
def tick(event_id):
    event = Event.objects.select_for_update(skip_locked=True).filter(
        pk=event_id, ended=False, next_tick_at__lte=timezone.now(),
    ).first()
    if not event:
        return
    try:
        error = advance(event, current_round(event), 'tick')
    except spotify.ERRORS as exc:
        error = exc
    if error:
        event.playback_error, delay = spotify.playback_failure(error)
        event.next_tick_at = timezone.now() + timedelta(seconds=delay)
    else:
        event.playback_error = ''
        event.next_tick_at = next_deadline(event)
    event.save(update_fields=['playback_error', 'next_tick_at'])
