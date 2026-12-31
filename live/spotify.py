"""Live uses the registered Queuesome callback and event-scoped credentials."""
import json
import secrets

import spotipy
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from requests import RequestException
from spotipy.cache_handler import MemoryCacheHandler
from spotipy.exceptions import SpotifyException, SpotifyOauthError
from spotipy.oauth2 import SpotifyOAuth

from .models import Event


class DeviceUnavailable(Exception):
    pass


ERRORS = (DeviceUnavailable, SpotifyException, SpotifyOauthError, RequestException)


def configured():
    return bool(settings.CLIENT_ID and settings.CLIENT_SECRET)


def oauth():
    return SpotifyOAuth(
        client_id=settings.CLIENT_ID, client_secret=settings.CLIENT_SECRET,
        scope=settings.SCOPE, redirect_uri=settings.URI, open_browser=False, show_dialog=True,
        cache_handler=MemoryCacheHandler(), requests_timeout=5,
    )


def exchange(code):
    return oauth().get_access_token(code, check_cache=False)


def client(event):
    if not event.token_info or event.ended:
        raise DeviceUnavailable
    info = json.loads(event.token_info)
    manager = oauth()
    if manager.is_token_expired(info):
        info = manager.refresh_access_token(info['refresh_token'])
        Event.objects.filter(pk=event.pk, ended=False).update(token_info=info)
        event.token_info = json.dumps(info)
    return spotipy.Spotify(auth=info['access_token'], requests_timeout=5,
                           retries=0, status_retries=0)


def active_device(player, expected=None):
    for device in player.devices()['devices']:
        if (device.get('is_active') and device.get('id') and not device.get('is_restricted')
                and (expected is None or device['id'] == expected)):
            return device
    raise DeviceUnavailable


def play(event, uri):
    player = client(event)
    # A response can be lost after Spotify accepts a command. Don't restart the song.
    state = player.current_playback() or {}
    # The host's playlist can reach the same song by chance, which is not our command.
    if (sounding(event, state, uri) and not state.get('context')
            and (state.get('progress_ms') or 0) < event.song_seconds * 1000):
        return
    active_device(player, event.device_id)
    player.start_playback(device_id=event.device_id, uris=[uri])


def play_playlist(event):
    player = client(event)
    if sounding(event, player.current_playback() or {}, event.playlist_uri):
        return
    active_device(player, event.device_id)
    player.start_playback(device_id=event.device_id, context_uri=event.playlist_uri)


def sounding(event, state, uri):
    """Whether this track or playlist is audible on the party's device."""
    return ((state.get('device') or {}).get('id') == event.device_id and state.get('is_playing')
            and uri in ((state.get('item') or {}).get('uri'), (state.get('context') or {}).get('uri')))


def stop(event, uri):
    player = client(event)
    if sounding(event, player.current_playback() or {}, uri):
        player.pause_playback(device_id=event.device_id)


def owned_event(request, event_id):
    return get_object_or_404(Event, pk=event_id, host_id=request.session.get('live_host'),
                             ended=False, sample=False)


@require_POST
def connect(request, event_id):
    event = owned_event(request, event_id)
    if not configured():
        raise PermissionDenied
    state = 'live-' + secrets.token_urlsafe(32)
    request.session['live_oauth'] = {'state': state, 'event': str(event.pk)}
    return redirect(oauth().get_authorize_url(state=state))


def callback(request):
    pending = request.session.pop('live_oauth', None)
    state = request.GET.get('state', '')
    if not pending or not state.isascii() or not secrets.compare_digest(pending['state'], state):
        return HttpResponseBadRequest('Invalid OAuth state.')
    event = owned_event(request, pending['event'])
    if request.GET.get('code') and not request.GET.get('error'):
        try:
            info = exchange(request.GET['code'])
        except ERRORS:
            info = None
        if info and info.get('access_token'):
            Event.objects.filter(pk=event.pk, ended=False).update(token_info=info)
    return redirect('live:host', event.pk)


@require_POST
def device(request, event_id):
    event = owned_event(request, event_id)
    if not event.token_info:
        return JsonResponse({'status': 'reconnect'})
    in_round = event.rounds.exists()
    try:
        speaker = active_device(client(event), event.device_id if in_round else None)
    except DeviceUnavailable:
        return JsonResponse({'status': 'inactive'})
    except SpotifyOauthError as error:
        return JsonResponse({'status': 'reconnect' if error.error == 'invalid_grant' else 'retry'})
    except SpotifyException as error:
        if error.http_status == 401:
            return JsonResponse({'status': 'reconnect'})
        delay = str(error.headers.get('Retry-After', ''))
        if error.http_status == 429 and delay.isdecimal():
            return JsonResponse({'status': 'retry', 'retry_after': int(delay)})
        return JsonResponse({'status': 'retry'})
    except RequestException:
        return JsonResponse({'status': 'retry'})

    name = speaker.get('name') or 'Spotify device'
    if not in_round and (speaker['id'], name) != (event.device_id, event.device_name):
        # A check started in the lobby may finish after the host starts a round.
        updated = Event.objects.filter(pk=event.pk, ended=False, rounds__isnull=True).update(
            device_id=speaker['id'], device_name=name,
        )
        if not updated:
            return JsonResponse({'status': 'retry'})
    return JsonResponse({
        'status': 'ready', 'name': name, 'type': (speaker.get('type') or 'speaker').lower(),
    })


def playback_failure(error, playlist=False):
    message = 'Check your active Spotify device. Playback will retry automatically.'
    delay = 10
    if isinstance(error, SpotifyException):
        if error.http_status == 403 or 'Restriction violated' in str(error.msg):
            message = ('Spotify blocked playback. Play a song in Spotify on the selected '
                       'device and check that the account supports playback control. '
                       'We’ll retry automatically.')
            delay = 20
        elif error.http_status == 429:
            retry = str(error.headers.get('Retry-After', ''))
            delay = max(30, int(retry)) if retry.isdecimal() else 30
            message = 'Spotify is busy. We’ll retry automatically.'
    if playlist and isinstance(error, SpotifyException) and error.http_status in (400, 404):
        message, delay = 'Spotify couldn’t open your playlist. Check that it’s public.', 60
    return message, delay
