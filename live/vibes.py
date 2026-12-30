from datetime import timedelta
from django.utils import timezone
from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from utils.util_party import draw_vibe_indices, standard_vibes
from utils.util_user import draw_leader

from .models import Event


# Generous playtest windows. A completed selection advances immediately.
VIBE_WINDOW = timedelta(minutes=5)
SONG_WINDOW = timedelta(minutes=10)


def current_round(event):
    """The oldest unfinished queue, including a queue awaiting Spotify."""
    turns = event.rounds.filter(chooser__isnull=False).select_related('chooser')
    return turns.filter(phase__in=('ready', 'playing')).first() or turns.last()


def selection_round(event):
    return event.rounds.filter(chooser__isnull=False).select_related('chooser').last()


def start_round(event, previous=None):
    """Called with the event locked so repeated starts keep the same draw."""
    if event.ended or (previous and previous.position >= event.round_count) or selection_round(event) != previous:
        return
    active = event.teams.filter(members__is_captain=True)
    cycle = previous.cycle if previous else 1
    picked = event.rounds.filter(cycle=cycle, chooser__isnull=False).values('chooser_id')
    chooser = draw_leader(active, picked=picked)
    if not chooser and previous:
        cycle += 1
        chooser = draw_leader(active, last=previous.chooser_id)
    if not chooser:
        return
    pool = list(standard_vibes().exclude(
        display__in=event.rounds.filter(chooser__isnull=False).values('category')
    ).values_list('pk', flat=True))
    if not pool:
        return
    # Older local previews already saved two host-entered categories.
    turn, _ = event.rounds.update_or_create(
        position=previous.position + 1 if previous else 1,
        defaults={'cycle': cycle, 'chooser': chooser, 'category': '', 'phase': 'vibe',
                  'deadline': timezone.now() + VIBE_WINDOW},
    )
    turn.eligible_teams.set(active)
    turn.choices.set([pool[i] for i in draw_vibe_indices(len(pool))])
    return turn


def offered(turn):
    return turn.choices.filter(visible=True, special=False).order_by('order', 'pk')


def lock_category(turn, choice):
    turn.category = choice.display
    turn.phase = 'songs'
    turn.deadline = timezone.now() + SONG_WINDOW
    turn.save(update_fields=['category', 'phase', 'deadline'])


@transaction.atomic
def submit_vibe(member, round_id, action, category):
    event = Event.objects.select_for_update().get(pk=member.event_id)
    turn = selection_round(event)
    if event.ended or not turn or turn.pk != round_id or member.team_id != turn.chooser_id:
        raise PermissionDenied
    if turn.phase != 'vibe' or (turn.deadline and turn.deadline <= timezone.now()):
        return
    if action == 'lock' and not member.is_captain:
        raise PermissionDenied
    choice = forms.ModelChoiceField(queryset=offered(turn)).clean(category)
    if action == 'propose':
        # Keep the existing distinct category pool for the captain and timeout draw.
        _, created = turn.nominations.get_or_create(member=member, defaults={'category': choice})
        if created:
            turn.proposals.add(choice)
    elif action == 'lock' and turn.proposals.filter(pk=choice.pk).exists():
        lock_category(turn, choice)
    else:
        raise ValidationError('Choose a team proposal.')
