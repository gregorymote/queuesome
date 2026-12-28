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
