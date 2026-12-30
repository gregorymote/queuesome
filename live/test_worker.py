from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from party.models import Library
from .models import Event
from .test_songs import PartyFixture
from . import spotify


@override_settings(QUEUESOME_LIVE_ENABLED=True, LIVE_WORKER_ENABLED=True)
class WorkerTests(PartyFixture, TestCase):
    def run_once(self):
        call_command('live_clock', once=True)

    def test_host_sets_round_count(self):
        self.assertContains(self.client.get('/live/?new=1'), 'Number of rounds')
        for value in [0, 5]:
            self.assertEqual(self.client.post('/live/', {'name': 'Invalid', 'round_count': value}).status_code, 200)
        for i in range(4):
            Library.objects.create(name=f'Pool {i}', visible=True)
        self.assertEqual(self.client.get('/live/?new=1').context['form']['round_count'].value(), 5)
        self.client.post('/live/', {'name': 'Longer', 'round_count': 4})
        self.assertEqual(Event.objects.get(name='Longer').round_count, 4)

    def test_no_host_four_rounds_fair_draw_and_limit(self):
        Event.objects.update(round_count=4)
        self.add_team('Third')
        for i in range(4):
            Library.objects.create(name=f'Pool {i}', visible=True)
        now = timezone.now()
        for i in range(1, 5):
            turn = self.event.rounds.last()
            self.assertEqual(turn.position, i)
            turn.phase = 'songs'
            turn.category = turn.choices.first().display
            turn.deadline = now
            turn.save()
            turn.songs.create(team=self.team, proposed_by=self.team.members.first(),
                              track_id='coast', title='Coast', artist='Test')
            Event.objects.update(next_tick_at=now)
            with patch('django.utils.timezone.now', return_value=now):
                self.run_once()
                self.run_once()
            turn.refresh_from_db()
            self.assertEqual(turn.phase, 'playing')
            self.assertEqual(turn.plays.count(), 1)
            self.assertEqual(self.event.rounds.count(), min(i+1, 4))
            now = turn.deadline
            with patch('django.utils.timezone.now', return_value=now):
                self.run_once()
        turns = list(self.event.rounds.all())
        self.assertEqual(len({t.chooser_id for t in turns[:3]}), 3)
        self.assertNotEqual(turns[2].chooser_id, turns[3].chooser_id)
        self.assertEqual(len({t.category for t in turns}), 4)
        self.event.refresh_from_db()
        self.assertIsNone(self.event.next_tick_at)

    def test_no_host_spotify_retry_restart_and_end(self):
        self.lock_vibe()
        for guest, track in [(self.captain, 'coast'), (self.rival, 'orbit')]:
            self.propose(guest, track)
            guest.post(self.songs, {'action': 'lock', 'result': track})
        Event.objects.update(sample=False)
        self.assertContains(self.client.get(self.host), 'data-worker')
        with patch('live.spotify.play', side_effect=spotify.DeviceUnavailable) as play:
            self.run_once()
            self.run_once()
            self.assertEqual(play.call_count, 1)
        self.assertFalse(self.turn.plays.exists())
        self.event.refresh_from_db()
        self.assertGreater(self.event.next_tick_at, timezone.now())
        self.assertContains(self.client.get(self.host), 'Check your active Spotify device')
        with patch('live.spotify.play') as play, patch('live.spotify.stop'):
            with patch('django.utils.timezone.now', return_value=self.event.next_tick_at):
                self.run_once()
                self.run_once()
            first, second = self.turn.plays.all()

            play.assert_called_once_with(self.event, first.track_id)
            with patch("django.utils.timezone.now", return_value=first.starts_at):
                self.assertContains(self.client.get(self.tv), first.title)
            with patch('django.utils.timezone.now', return_value=second.starts_at):
                self.run_once()
                self.run_once()
            self.assertEqual(play.call_count, 2)
            self.client.post(self.host + 'control/', {'turn': self.turn.pk, 'action': 'end'})
            self.event.refresh_from_db()
            self.assertIsNone(self.event.next_tick_at)
            self.run_once()
            self.assertEqual(play.call_count, 2)

    def test_teams_can_pick_several_rounds_ahead_without_replacing_playback(self):
        Event.objects.update(round_count=3)
        for name in ['Beach', 'Camping']:
            Library.objects.create(name=name, visible=True)
        for i in range(1, 4):
            self.turn = self.event.rounds.last()
            self.assertEqual(self.turn.position, i)
            self.vibe = self.turn.choices.first()
            self.lock_vibe()
            self.songs = self.lobby + f'songs/{self.turn.pk}/'
            for guest in (self.captain, self.rival):
                self.propose(guest)
                guest.post(self.songs, {'action': 'lock', 'result': 'coast'})
            self.run_once()
        for i in range(1, 4):
            current = self.event.rounds.get(phase='playing')
            self.assertEqual(current.position, i)
            self.assertEqual(self.event.rounds.filter(phase='ready').count(), 3-i)
            with patch('django.utils.timezone.now', return_value=current.deadline):
                self.run_once()
        self.assertEqual(self.event.rounds.filter(phase='results').count(), 3)

    @patch('live.spotify.play')
    def test_delayed_restart_preserves_unheard_pick_and_voting_window(self, play):
        self.lock_vibe()
        for guest, track in [(self.captain, 'coast'), (self.rival, 'orbit')]:
            self.propose(guest, track)
            guest.post(self.songs, {'action': 'lock', 'result': track})
        Event.objects.update(sample=False)
        self.client.post(self.host + 'control/', {'turn': self.turn.pk, 'action': 'tick'})
        play.assert_not_called()
        self.run_once()
        first, second = self.turn.plays.all()

        delayed = second.ends_at + timedelta(seconds=5)
        with patch('django.utils.timezone.now', return_value=delayed):
            play.side_effect = spotify.SpotifyException(429, -1, 'busy', headers={'Retry-After': '47'})
            self.run_once()
        self.event.refresh_from_db()
        retry = delayed + timedelta(seconds=47)
        self.assertEqual(self.event.next_tick_at, retry)
        play.side_effect = None
        with patch('django.utils.timezone.now', return_value=retry):
            self.run_once()
        second.refresh_from_db()
        self.assertTrue(second.commanded)
        self.assertEqual(second.starts_at, retry)
        self.assertEqual(second.ends_at, retry + timedelta(seconds=60))
        play.assert_called_with(self.event, second.track_id)
