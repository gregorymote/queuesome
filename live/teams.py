from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Event, Member, Team


@transaction.atomic
def join_team(guest_id, party_code, user_name, team_name=None, team_id=None):
    # Serialize membership decisions across codes for the same event.
    event_id = Team.objects.filter(event__ended=False, code=party_code.upper()).values_list('event_id', flat=True).first()
    if event_id is None:
        raise ValidationError({'party_code': 'Check your team code.'})
    event = Event.objects.select_for_update().get(pk=event_id)
    team = event.teams.filter(code=party_code.upper(), closed=False).first()
    if event.ended or not team or (team_id and str(team.pk) != team_id):
        raise ValidationError({'party_code': 'Check your team code.'})
    existing = event.members.filter(guest_id=guest_id).first()
    if existing:
        return existing

    first = not team.members.exists()
    if first:
        if not team_name:
            raise ValidationError({'team_name': 'Name your team to join as captain.'})
        team.name = team_name
        team.save(update_fields=['name'])

    return Member.objects.create(
        event=event, team=team, guest_id=guest_id, name=user_name, is_captain=first,
    )
