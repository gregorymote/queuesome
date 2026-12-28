"""Public, read-only presentation data for the room display."""
from functools import lru_cache
from urllib.parse import urlsplit

import segno
from django.urls import reverse

from .playback import results
from .songs import audience_context


@lru_cache(maxsize=16)
def join_qr(url):
    return segno.make_qr(url).svg_data_uri(scale=8, light='white')


def display_context(request, event):
    context = audience_context(event)
    turn = context['turn']
    context.update(
        party_name=event.name,
        team_names=[f'{team.emoji} {team.name}' for team in event.teams.exclude(name='').order_by('pk')],
        listeners=event.members.count(),
    )
    if not event.ended:
        url = request.build_absolute_uri(reverse('live:join'))
        context['join_address'] = url.split('://', 1)[1]
        if urlsplit(url).hostname not in {'localhost', '127.0.0.1', '::1', 'testserver'}:
            context['qr'] = join_qr(url)
    if context.get('playing'):
        context['track_count'] = turn.plays.count()
    if turn and turn.position > 1 and 'reveals' not in context:
        context.update(results(event))
    # Fan totals cover the entire event. Only the latest reveal rotates on TV.
    if 'reveals' in context:
        context['reveals'] = context['reveals'][-1:]
    return context
