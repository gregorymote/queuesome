from unittest.mock import Mock, patch

from django.test import Client, TestCase, override_settings

from .models import Event
from .test_teams import create_event


@override_settings(QUEUESOME_LIVE_ENABLED=True, CLIENT_ID='test', CLIENT_SECRET='test')
class DeviceTests(TestCase):
    def setUp(self):
        self.host = create_event(self.client)
        self.event = Event.objects.get()
        self.client.post(self.host)
        self.team = self.event.teams.get()
        self.guest = Client()
        self.guest.post('/live/join/', {'party_code': self.team.code,
                         'team_name': 'Rock', 'user_name': 'Pat'})

    def test_host_must_connect_and_use_active_device(self):
        self.assertContains(self.client.get(self.host), 'Connect Spotify')
        self.assertEqual(self.guest.post(self.host + 'connect/').status_code, 404)
        self.client.post(self.host + 'start/')
        self.assertFalse(self.event.rounds.exists())
        redirect = self.client.post(self.host + 'connect/')
        self.assertIn('accounts.spotify.com', redirect.url)
        state = self.client.session['live_oauth']['state']
        with patch('live.spotify.exchange', return_value={'access_token': 'secret'}) as exchange:
            response = self.client.get('/party/auth/', {'state': state, 'code': 'abc'})
            self.assertRedirects(response, self.host)
            exchange.assert_called_once_with('abc')
            self.assertEqual(self.client.get('/party/auth/', {'state': state, 'code': 'abc'}).status_code, 400)
        self.assertNotContains(self.client.get(self.host), 'secret')
        with patch('live.spotify.client') as build:
            player = build.return_value
            player.devices.return_value = {'devices': []}
            self.client.post(self.host + 'device/')
            self.assertContains(self.client.get(self.host), 'Open Spotify')
            player.devices.return_value = {'devices': [
                {'id': 'room', 'is_active': True, 'name': 'Kitchen', 'type': 'Speaker'}]}
            self.client.post(self.host + 'device/')
            self.assertContains(self.client.get(self.host), 'Kitchen')
            player.devices.return_value = {'devices': []}
            self.client.post(self.host + 'start/')
            self.assertFalse(self.event.rounds.exists())

    def test_wrong_state_rejected(self):
        self.client.post(self.host + 'connect/')
        self.assertEqual(self.client.get('/party/auth/', {'state': 'wrong', 'code': 'abc'}).status_code, 400)
        self.event.refresh_from_db()
        self.assertFalse(self.event.token_info)

    def test_playback_never_switches_to_another_device(self):
        from . import spotify
        self.event.device_id = 'room'
        player = Mock()
        player.devices.return_value = {'devices': [{'id': 'elsewhere', 'is_active': True}]}
        with patch('live.spotify.client', return_value=player):
            with self.assertRaises(spotify.DeviceUnavailable):
                spotify.play(self.event, 'spotify:track:abc')
            player.start_playback.assert_not_called()
            player.devices.return_value['devices'][0]['id'] = 'room'
            spotify.play(self.event, 'spotify:track:abc')
            player.start_playback.assert_called_once_with(device_id='room', uris=['spotify:track:abc'])

    def test_search_result_belongs_to_requesting_member_and_round(self):
        from party.models import Library
        from .models import Round

        self.event.token_info = {'access_token': 'secret'}
        self.event.device_id = 'room'
        self.event.save()
        Library.objects.create(name='Road trip', visible=True)
        with patch('live.spotify.client') as build:
            player = build.return_value
            player.devices.return_value = {'devices': [{'id': 'room', 'is_active': True}]}
            self.client.post(self.host + 'start/')
            turn = Round.objects.get()
            turn.phase = 'songs'
            turn.category = 'Road trip'
            turn.save()
            url = f'/live/lobby/{self.event.pk}/songs/{turn.pk}/'
            player.search.return_value = {'tracks': {'items': [{
                'name': 'Blue', 'artists': [{'name': 'Ocean'}],
                'uri': 'spotify:track:blue', 'duration_ms': 40000,
                'album': {'images': [{'url': 'https://i.scdn.co/blue'}]},
            }]}}
            response = self.guest.get(url, {'search': 'blue'})
            self.assertContains(response, 'Ocean')
            self.assertNotContains(response, 'secret')
            value = response.context['tracks'][0].track_id
            self.assertNotEqual(value, 'spotify:track:blue')
            data = {'action': 'propose', 'result': value}
            other = Client()
            other.post('/live/join/', {'party_code': self.team.code, 'user_name': 'New'})
            self.assertEqual(other.post(url, data).status_code, 400)
            self.assertEqual(self.guest.post(url, data).status_code, 302)
            self.assertEqual(turn.songs.get().track_id, 'spotify:track:blue')
            self.assertEqual(turn.songs.get().duration_ms, 40000)

    def test_explicit_rehearsal_can_never_bypass_spotify_outside_development(self):
        for environment, sample in [('development', True), ('staging', False), ('production', False)]:
            with self.settings(ENVIRONMENT=environment):
                self.client.post('/live/', {'name': environment, 'music': 'sample'})
                self.assertEqual(Event.objects.get(name=environment).sample, sample)

    def authorize(self):
        self.event.token_info = {'access_token': 'secret'}
        self.event.save()

    def test_host_device_card_replaces_manual_checks(self):
        page = self.client.get(self.host)
        self.assertContains(page, 'data-device-card')
        self.assertContains(page, 'Connect Spotify')
        self.authorize()
        page = self.client.get(self.host)
        self.assertContains(page, 'js/live-device.')
        self.assertContains(page, 'Checking Spotify')
        self.assertNotContains(page, 'Check active device')
        self.assertNotContains(page, 'Reconnect Spotify')
        self.assertNotContains(self.client.get(self.host, HTTP_X_LIVE_STATE='1'), 'data-device-card')
        self.assertEqual(self.guest.post(self.host + 'device/').status_code, 404)
        self.assertEqual(self.client.get(self.host + 'device/').status_code, 405)

    @patch('live.spotify.client')
    def test_auto_check_reports_status_and_keeps_the_room_during_rounds(self, build):
        self.authorize()
        devices = build.return_value.devices
        url = self.host + 'device/'
        devices.return_value = {'devices': []}
        self.assertEqual(self.client.post(url).json()['status'], 'inactive')
        speaker = {'id': 'room', 'is_active': True, 'name': 'Kitchen', 'type': 'Computer'}
        devices.return_value = {'devices': [speaker]}
        self.assertEqual(self.client.post(url).json(), {
            'status': 'ready', 'name': 'Kitchen', 'type': 'computer',
        })
        self.assertEqual(self.client.post(url).json()['status'], 'ready')
        self.event.rounds.create(position=1)
        speaker['id'] = 'elsewhere'
        self.assertEqual(self.client.post(url).json()['status'], 'inactive')
        self.event.refresh_from_db()
        self.assertEqual(self.event.device_id, 'room')

    @patch('live.spotify.client')
    def test_device_errors_preserve_selection_and_distinguish_reconnect(self, build):
        from spotipy.exceptions import SpotifyException
        self.authorize()
        self.event.device_id = 'room'
        self.event.save()
        for code, status in [(503, 'retry'), (401, 'reconnect'), (429, 'retry')]:
            build.return_value.devices.side_effect = SpotifyException(
                code, -1, 'secret', headers={'Retry-After': '45'})
            response = self.client.post(self.host + 'device/')
            self.assertEqual(response.json()['status'], status)
            self.assertNotContains(response, 'secret')
            if code == 429:
                self.assertEqual(response.json()['retry_after'], 45)
        self.event.refresh_from_db()
        self.assertEqual(self.event.device_id, 'room')

    @patch('live.spotify.exchange', return_value={'access_token': 'updated'})
    def test_reconnect_during_round_preserves_target(self, exchange):
        self.authorize()
        self.event.device_id = 'room'
        self.event.save()
        self.event.rounds.create(position=1)
        self.client.post(self.host + 'connect/')
        state = self.client.session['live_oauth']['state']
        self.client.get('/party/auth/', {'state': state, 'code': 'abc'})
        self.event.refresh_from_db()
        self.assertEqual(self.event.device_id, 'room')

    @patch('live.spotify.client')
    def test_early_search_result_still_works_late_in_the_song_window(self, build):
        from datetime import timedelta
        from django.utils import timezone
        from .songs import resolve_track, search_tracks
        turn = self.event.rounds.create(position=1, chooser=self.team)
        member = self.team.members.get()
        build.return_value.search.return_value = {'tracks': {'items': [
            {'uri': 'spotify:track:abc', 'name': 'Title', 'artists': [{'name': 'Artist'}]},
        ]}}
        now = timezone.now().timestamp()
        with patch('django.core.signing.time.time', return_value=now):
            result = search_tracks(member, turn, 'title')[0].track_id
        with patch('django.core.signing.time.time', return_value=now + timedelta(minutes=9).total_seconds()):
            self.assertEqual(resolve_track(member, turn, result).title, 'Title')

    @patch('live.spotify.client')
    def test_end_ignores_unrelated_music_after_a_track_finishes(self, build):
        from . import spotify
        self.event.device_id = 'room'
        player = build.return_value
        player.current_playback.return_value = {
            'device': {'id': 'room'}, 'item': {'uri': 'spotify:track:other'}, 'is_playing': True,
        }
        spotify.stop(self.event, 'spotify:track:ours')
        player.pause_playback.assert_not_called()

    def test_oauth_denial_and_exchange_failure_leave_host_disconnected(self):
        from . import spotify
        with patch('live.spotify.oauth') as oauth:
            oauth.return_value.get_authorize_url.return_value = '/authorize/'
            oauth.return_value.get_access_token.side_effect = spotify.RequestException()
            for params in [{'error': 'access_denied'}, {'code': 'failed'}]:
                self.client.post(self.host + 'connect/')
                params['state'] = self.client.session['live_oauth']['state']
                self.assertRedirects(self.client.get('/party/auth/', params), self.host)
            self.event.refresh_from_db()
            self.assertFalse(self.event.token_info)
        with self.settings(CLIENT_ID=''):
            self.assertEqual(self.client.post(self.host + 'connect/').status_code, 403)

    @patch('live.spotify.client')
    def test_device_race_and_unavailable_provider(self, build):
        from . import spotify
        url = self.host + 'device/'
        self.assertEqual(self.client.post(url).json()['status'], 'reconnect')
        self.authorize()
        devices = build.return_value.devices
        for error, status in [(spotify.SpotifyOauthError('expired', error='invalid_grant'), 'reconnect'),
                              (spotify.RequestException(), 'retry')]:
            devices.side_effect = error
            self.assertEqual(self.client.post(url).json()['status'], status)

        def start_during_check():
            self.event.rounds.create(position=1)
            return {'devices': [{'id': 'new', 'is_active': True}]}

        devices.side_effect = start_during_check
        self.assertEqual(self.client.post(url).json()['status'], 'retry')

    @patch('live.spotify.client')
    def test_stop_our_track_and_default_retry_delay(self, build):
        from . import spotify
        self.event.device_id = 'room'
        player = build.return_value
        player.current_playback.return_value = {
            'device': {'id': 'room'}, 'item': {'uri': 'ours'}, 'is_playing': True,
        }
        spotify.stop(self.event, 'ours')
        player.pause_playback.assert_called_once_with(device_id='room')
        self.assertEqual(spotify.playback_failure(spotify.SpotifyException(500, -1, 'error'))[1], 10)
