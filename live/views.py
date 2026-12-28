import uuid
from functools import wraps

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from game.forms import searchForm
from utils.join_codes import save_with_join_code
from utils.util_party import standard_vibes

from .display import display_context
from .forms import JoinTeamForm, PartyForm, TeamCodeForm
from .models import Event, Member, Team
from .songs import audience_context, search_tracks, song_context, song_round, submit_song
from . import spotify
from .playback import advance, display_state, like
from .teams import join_team
from .vibes import current_round, offered, start_round, submit_vibe


def live_only(view):
    @wraps(view)
    @never_cache
    def gated(request, *args, **kwargs):
        if not settings.QUEUESOME_LIVE_ENABLED:
            raise Http404
        return view(request, *args, **kwargs)
    return gated


def render_screen(request, screen, context):
    suffix = '_state' if request.headers.get('X-Live-State') == '1' else ''
    response = render(request, f'live/{screen}{suffix}.html', context)
    response['X-Live-Time'] = int(timezone.now().timestamp() * 1000)
    return response


@live_only
@require_http_methods(['GET', 'HEAD', 'POST'])
def setup(request):
    form = PartyForm(request.POST if request.method == 'POST' else None)
    if form.is_valid():
        event = form.save(commit=False)
        event.sample = settings.ENVIRONMENT == 'development' and (
            not spotify.configured() or request.POST.get('music') == 'sample'
        )
        event.host_id = request.session.setdefault('live_host', str(uuid.uuid4()))
        event.save()
        return redirect('live:host', event.pk)
    parties = Event.objects.filter(host_id=request.session.get('live_host'), ended=False).order_by('name')
    return render(request, 'live/setup.html', {
        'form': form,
        'parties': parties,
        'local': settings.ENVIRONMENT == 'development',
        'spotify_ready': spotify.configured(),
        'creating': request.GET.get('new') == '1' or form.is_bound,
    })


@live_only
@require_http_methods(['GET', 'HEAD', 'POST'])
def host(request, event_id):
    event = get_object_or_404(Event, pk=event_id, host_id=request.session.get('live_host'))
    if request.method == 'POST':
        if event.ended:
            raise PermissionDenied
        save_with_join_code(Team(event=event), 'code')
        return redirect('live:host', event.pk)
    return render_screen(request, 'host', {
        'event': event,
        **audience_context(event),
        'has_vibes': standard_vibes().exists(),
        'tv_url': reverse('live:tv', args=[event.display_id]),
    })


@live_only
@require_POST
@transaction.atomic
def start(request, event_id):
    event = get_object_or_404(
        Event.objects.select_for_update(), pk=event_id, host_id=request.session.get('live_host'),
    )
    if event.ended or current_round(event):
        return redirect('live:host', event.pk)
    if not event.sample:
        if not event.device_id:
            return redirect('live:host', event.pk)
        try:
            spotify.active_device(spotify.client(event), event.device_id)
        except spotify.ERRORS:
            event.device_id = event.device_name = ""
            event.save(update_fields=["device_id", "device_name"])
            return redirect("live:host", event.pk)
    start_round(event)
    return redirect('live:host', event.pk)


@live_only
@require_safe
def tv(request, display_id):
    event = get_object_or_404(Event, display_id=display_id)
    return render_screen(request, 'tv', display_context(request, event))


@live_only
@require_http_methods(['GET', 'HEAD', 'POST'])
def join(request):
    code_form = TeamCodeForm(request.POST if request.method == 'POST' else None)
    form = code_form
    team = None
    if code_form.is_valid():
        code = code_form.cleaned_data['party_code'].upper()
        team = Team.objects.filter(code=code, event__ended=False).first()
        if team is None:
            code_form.add_error('party_code', 'Check your team code.')
        elif request.POST.get('step') == 'lookup':
            form = JoinTeamForm(team=team, initial={'party_code': code})
        else:
            form = JoinTeamForm(request.POST, team=team)
            if form.is_valid():
                guest_id = request.session.setdefault('live_guest', str(uuid.uuid4()))
                try:
                    member = join_team(guest_id, **form.cleaned_data)
                except ValidationError as error:
                    form.add_error(None, error)
                else:
                    return redirect('live:lobby', member.event_id)
    return render(request, 'live/join.html', {'form': form, 'team': team})


def get_member(request, event_id):
    return get_object_or_404(
        Member.objects.select_related('team', 'event'),
        event_id=event_id, guest_id=request.session.get('live_guest'),
    )


@live_only
@require_safe
def lobby(request, event_id):
    member = get_member(request, event_id)
    turn = current_round(member.event)
    context = {'member': member, **display_state(member.event, turn, member)}
    if turn and turn.phase in ('songs', 'ready') and not member.event.ended:
        context.update(song_context(member, turn))
    elif turn and turn.chooser_id == member.team_id:
        context['choices'] = offered(turn)
        context['proposals'] = turn.proposals.order_by('pk')
    return render_screen(request, 'lobby', context)


@live_only
@require_POST
def vibe(request, event_id, round_id):
    member = get_member(request, event_id)
    try:
        submit_vibe(member, round_id, request.POST.get('action'), request.POST.get('category', ''))
    except ValidationError as error:
        return HttpResponseBadRequest(error.messages[0])
    return redirect('live:lobby', event_id)


@live_only
@require_http_methods(['GET', 'HEAD', 'POST'])
def songs(request, event_id, round_id):
    member = get_member(request, event_id)
    fragment = request.headers.get('X-Live-Picker')
    if request.method == 'POST':
        try:
            turn = submit_song(member, round_id, request.POST.get('action'), request.POST.get('result'))
        except ValidationError as error:
            return HttpResponseBadRequest(error.messages[0])
        except PermissionDenied:
            if fragment:
                return JsonResponse({'closed': True}, status=409)
            raise
        if not fragment:
            return redirect('live:lobby', event_id)

    else:
        try:
            turn = song_round(member, round_id)
        except PermissionDenied:
            if fragment:
                return JsonResponse({'closed': True}, status=409)
            return redirect('live:lobby', event_id)
    team = song_context(member, turn)
    if fragment == 'team':
        return render(request, 'live/team_songs.html', {
            'member': member, 'turn': turn, 'in_picker': True, **team,
        })
    if team.get('pick'):
        if fragment:
            return JsonResponse({'closed': True}, status=409)
        return redirect('live:lobby', event_id)
    query = request.GET.get('search', '')[:100]
    try:
        tracks = search_tracks(member, turn, query)
    except spotify.ERRORS:
        tracks = None
    template = 'song_results.html' if fragment == 'results' else 'live/songs.html'
    return render(request, template, {
        'member': member, 'action_label': 'Propose', **team,
        'remote': not member.event.sample,
        'now': timezone.now(),
        'turn': turn,
        'form': searchForm(initial={'search': query}),
        'tracks': tracks,
    })


@live_only
@require_POST
def control(request, event_id):
    action = request.POST.get('action')
    if action not in {'tick', 'play', 'next', 'end'}:
        return HttpResponseBadRequest()
    try:
        with transaction.atomic():
            event = get_object_or_404(
                Event.objects.select_for_update(), pk=event_id, host_id=request.session.get('live_host'),
            )
            turn = current_round(event)
            if turn and not event.ended and str(turn.pk) == request.POST.get('turn'):
                failure = advance(event, turn, action)
            else:
                failure = None
        if failure:
            raise failure
    except spotify.ERRORS as error:
        message = 'Check your active Spotify device. Playback will retry automatically.'
        delay = 10
        if isinstance(error, spotify.SpotifyException):
            if error.http_status == 403 or 'Restriction violated' in str(error.msg):
                message = ('Spotify blocked playback. Play a song in Spotify on the selected '
                           'device and check that the account supports playback control. '
                           'We’ll retry automatically.')
                delay = 20
            elif error.http_status == 429:
                retry = str(error.headers.get('Retry-After', ''))
                delay = max(30, int(retry)) if retry.isdecimal() else 30
                message = 'Spotify is busy. We’ll retry automatically.'
        return JsonResponse({'error': message, 'retry_after': delay}, status=503)
    return JsonResponse({'ok': True})


@live_only
@require_POST
@transaction.atomic
def like_song(request, event_id, play_id):
    member = get_member(request, event_id)
    event = Event.objects.select_for_update().get(pk=event_id)
    like(event, member, play_id)
    return redirect('live:lobby', event_id)
