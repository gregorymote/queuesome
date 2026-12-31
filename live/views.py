import uuid
from functools import wraps

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from game.forms import searchForm
from utils.emoji import TEAM_EMOJIS
from utils.join_codes import save_with_join_code
from utils.util_party import standard_vibes

from .clock import tick, worker_active
from .display import display_context, join_qr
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
        label = request.POST.get('label', '').strip()
        if len(label) > 40:
            return HttpResponseBadRequest('Use 40 characters or fewer.')
        save_with_join_code(Team(event=event, label=label), 'code')
        return redirect('live:host', event.pk)
    context = audience_context(event)
    turn = context['turn']
    selection = context.get('upcoming') or turn
    if turn and not event.ended:
        context['selection'] = selection
        if context.get('playing'):
            context['track_count'] = turn.plays.count()
        if selection.phase == 'songs':
            context['eligible_ids'] = set(selection.eligible_teams.values_list('pk', flat=True))
            context['submitted_ids'] = set(selection.songs.filter(selected=True).values_list('team_id', flat=True))
    return render_screen(request, 'host', {
        'event': event,
        **context,
        'teams': event.teams.annotate(size=Count('members')).order_by('pk'),
        'worker': worker_active(event),
        'has_vibes': not turn and standard_vibes().exists(),
        'tv_url': reverse('live:tv', args=[event.display_id]),
    })


@live_only
@require_POST
@transaction.atomic
def manage_team(request, event_id, team_id):
    event = get_object_or_404(Event.objects.select_for_update(), pk=event_id,
                              host_id=request.session.get('live_host'), ended=False)
    team = get_object_or_404(event.teams, pk=team_id)
    action = request.POST.get('action')
    if action == 'remove':
        if team.members.exists():
            return HttpResponseBadRequest('Team already in use. Close joining instead.', status=409)
        team.delete()
    elif action == 'label':
        team.label = request.POST.get('label', '').strip()
        if len(team.label) > 40:
            return HttpResponseBadRequest('Use 40 characters or fewer.')
        team.save(update_fields=['label'])
    elif action in ('close', 'open'):
        team.closed = action == 'close'
        team.save(update_fields=['closed'])
    else:
        return HttpResponseBadRequest()
    return redirect('live:host', event.pk)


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
    first = start_round(event)
    if first and settings.LIVE_WORKER_ENABLED:
        event.next_tick_at = first.deadline
        event.save(update_fields=['next_tick_at'])
    return redirect('live:host', event.pk)


@live_only
@require_safe
def tv(request, display_id):
    event = get_object_or_404(Event, display_id=display_id)
    return render_screen(request, 'tv', display_context(request, event))


@live_only
@require_http_methods(['GET', 'HEAD', 'POST'])
def join(request):
    scan = request.method == 'GET' and 'code' in request.GET
    data = request.POST if request.method == 'POST' else None
    if scan:
        data = {'party_code': request.GET['code']}
    team_id = request.GET.get('team') if scan else request.POST.get('team_id')
    code_form = TeamCodeForm(data)
    form = code_form
    team = None
    if code_form.is_valid():
        code = code_form.cleaned_data['party_code'].upper()
        team = Team.objects.filter(event__ended=False, closed=False, code=code).first()
        if team and team_id and str(team.pk) != team_id:
            team = None
        if team is None:
            code_form.add_error('party_code', 'Check your team code.')
        elif scan or request.POST.get('step') == 'lookup':
            form = JoinTeamForm(team=team, initial={'party_code': code})
        else:
            form = JoinTeamForm(request.POST, team=team)
            if form.is_valid():
                guest_id = request.session.setdefault('live_guest', str(uuid.uuid4()))
                try:
                    member = join_team(guest_id, team_id=team_id, **form.cleaned_data)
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


def invite_context(request, team):
    url = reverse('live:join', query={'code': team.code, 'team': team.pk})
    invite_url = request.build_absolute_uri(url)
    return {'invite_url': invite_url, 'team_qr': join_qr(invite_url)}


@live_only
@require_safe
def team_invite(request, event_id, team_id):
    team = get_object_or_404(
        Team, pk=team_id, event_id=event_id, closed=False, event__ended=False,
        event__host_id=request.session.get('live_host'),
    )
    return render(request, 'live/invite.html', {'team': team, **invite_context(request, team)})


@live_only
@require_safe
def lobby(request, event_id):
    member = get_member(request, event_id)
    turn = current_round(member.event)
    context = {'member': member, **display_state(member.event, turn, member)}
    turn = context.get('upcoming') or turn
    if turn and turn.phase in ('songs', 'ready') and not member.event.ended:
        context.update(song_context(member, turn))
    elif turn and turn.phase == 'vibe' and not member.event.ended and turn.chooser_id == member.team_id:
        context['nomination'] = turn.nominations.filter(member=member).select_related('category').first()
        context['choices'] = offered(turn)
        context['proposals'] = turn.proposals.order_by('pk')
    if not request.headers.get('X-Live-State') and not member.event.ended:
        context['emojis'] = TEAM_EMOJIS
        if not member.team.closed:
            context.update(invite_context(request, member.team))
    return render_screen(request, 'lobby', context)


@live_only
@require_POST
def emoji(request, event_id):
    member = get_member(request, event_id)
    icon = request.POST.get('emoji')
    if icon not in TEAM_EMOJIS:
        return HttpResponseBadRequest('Choose a team emoji.')
    if not Team.objects.filter(pk=member.team_id, event__ended=False).update(emoji=icon):
        raise PermissionDenied
    return redirect('live:lobby', event_id)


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
            if fragment:
                return JsonResponse({'error': error.messages[0]}, status=400)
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
    if team.get('pick') or team.get('own_song'):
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
        'member': member, **team,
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
                if settings.LIVE_WORKER_ENABLED and event.next_tick_at and action != 'end':
                    if not worker_active(event):
                        tick(event.pk)
                    return JsonResponse({'ok': True})
                failure = advance(event, turn, action)
            else:
                failure = None
        if failure:
            raise failure
    except spotify.ERRORS as error:
        message, delay = spotify.playback_failure(error)
        return JsonResponse({'error': message, 'retry_after': delay}, status=503)
    return JsonResponse({'ok': True})


@live_only
@require_POST
@transaction.atomic
def like_song(request, event_id, play_id):
    member = get_member(request, event_id)
    event = Event.objects.select_for_update().get(pk=event_id)
    liked = request.POST.get('liked', '1')
    if liked not in ('0', '1'):
        return HttpResponseBadRequest()
    like(event, member, play_id, liked == '1')
    if request.headers.get('X-Live-Like'):
        return JsonResponse({'liked': liked == '1'})
    return redirect('live:lobby', event_id)
