import json
import uuid
from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from . import spotify
from .clock import tick
from .models import Event
from .songs import resolve_track, search_tracks, song_round, submit_song
from .teams import join_team
from .test_songs import PartyFixture
from .vibes import submit_vibe


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class ServiceTests(PartyFixture, TestCase):
    def test_reject_invalid_joins_before_writing_membership(self):
        for code in ['BAD!', self.event.teams.get(name='').code]:
            with self.assertRaises(ValidationError):
                join_team(uuid.uuid4(), code, 'Test')
        self.assertEqual(self.event.members.count(), 3)

    def test_vibe_replay_and_invalid_action(self):
        captain = self.turn.chooser.members.get(is_captain=True)
        with self.assertRaises(ValidationError):
            submit_vibe(captain, self.turn.pk, 'lock', self.vibe.pk)
        for _ in range(2):
            submit_vibe(captain, self.turn.pk, 'propose', self.vibe.pk)
        self.assertEqual(self.turn.nominations.count(), 1)
        submit_vibe(captain, self.turn.pk, 'lock', self.vibe.pk)
        submit_vibe(captain, self.turn.pk, 'lock', self.vibe.pk)
        self.turn.refresh_from_db()
        self.assertEqual(self.turn.category, self.vibe.display)

    def test_song_replay_and_blank_spotify_lookup(self):
        self.lock_vibe()
        member = self.team.members.get(is_captain=True)
        submit_song(member, self.turn.pk, 'propose', 'coast')
        submit_song(member, self.turn.pk, 'lock', 'coast')
        submit_song(member, self.turn.pk, 'lock', 'coast')
        self.assertEqual(self.turn.songs.filter(selected=True).count(), 1)
        self.turn.eligible_teams.remove(self.team)
        with self.assertRaises(PermissionDenied):
            song_round(member, self.turn.pk)
        member.event.sample = False
        self.assertEqual(search_tracks(member, self.turn, ' '), [])
        self.assertIsNone(resolve_track(member, self.turn, 'x' * 6001))

    def test_disabled_worker_and_stale_claim(self):
        with self.settings(LIVE_WORKER_ENABLED=False), self.assertRaises(CommandError):
            call_command('live_clock', once=True)
        tick(self.event.pk)
        self.turn.refresh_from_db()
        self.assertEqual(self.turn.phase, 'vibe')

    @override_settings(LIVE_WORKER_ENABLED=True)
    @patch('live.management.commands.live_clock.close_old_connections')
    @patch('live.management.commands.live_clock.tick', side_effect=ValueError)
    def test_bad_event_does_not_stop_worker(self, transition, close):
        Event.objects.update(next_tick_at=timezone.now())
        with self.assertLogs('live.management.commands.live_clock', 'ERROR'):
            with self.assertRaises(ValueError):
                call_command('live_clock', once=True)
            with patch('live.management.commands.live_clock.time.sleep', side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    call_command('live_clock')
        self.assertEqual(transition.call_count, 2)
        close.assert_called_once()

    @patch('live.spotify.spotipy.Spotify')
    @patch('live.spotify.oauth')
    def test_refresh_and_reuse_credentials(self, oauth, client):
        with self.assertRaises(spotify.DeviceUnavailable):
            spotify.client(self.event)
        self.event.token_info = json.dumps({'access_token': 'old', 'refresh_token': 'refresh'})
        oauth.return_value.is_token_expired.side_effect = [True, False]
        oauth.return_value.refresh_access_token.return_value = {'access_token': 'new'}
        spotify.client(self.event)
        self.event.refresh_from_db()
        spotify.client(self.event)
        self.assertEqual(client.call_args.kwargs['auth'], 'new')
        oauth.return_value.refresh_access_token.assert_called_once_with('refresh')

    def test_expired_vibe_without_library_and_no_playback_to_stop(self):
        from .playback import advance
        self.turn.choices.clear()
        self.turn.deadline = timezone.now()
        self.turn.save()
        self.vibe.delete()
        advance(self.event, self.turn, 'tick')
        self.turn.refresh_from_db()
        self.assertEqual(self.turn.phase, 'results')
        self.event.sample = False
        advance(self.event, self.turn, 'end')
        self.assertTrue(self.event.ended)

    def test_track_length_caps_playback(self):
        from .playback import prepare_queue
        self.turn.songs.create(team=self.team, proposed_by=self.team.members.first(),
                               selected=True, duration_ms=9000, title='Short', track_id='abc')
        start = timezone.now()
        prepare_queue(self.turn, start)
        self.assertEqual((self.turn.deadline - start).total_seconds(), 4)

    def test_closing_team_invalidates_pending_join_and_late_team_waits(self):
        from .songs import song_context
        self.team.closed = True
        self.team.save()
        with self.assertRaises(ValidationError):
            join_team(uuid.uuid4(), self.team.code, 'New')
        self.turn.eligible_teams.remove(self.team)
        self.assertEqual(song_context(self.team.members.first(), self.turn), {'waiting': True})

    def test_unauthorized_captain_and_outsider_cannot_lock(self):
        captain = self.turn.chooser.members.get(is_captain=True)
        captain.is_captain = False
        with self.assertRaises(PermissionDenied):
            submit_vibe(captain, self.turn.pk, 'lock', self.vibe.pk)
        with self.assertRaises(PermissionDenied):
            submit_vibe(captain, -1, 'lock', self.vibe.pk)

    def test_late_team_gets_one_turn_in_current_rotation(self):
        from .vibes import start_round
        from party.models import Library
        first = self.turn.chooser
        other = self.other if first == self.team else self.team
        self.event.round_count = 7
        for pos, team in enumerate([other, first, other, first], 2):
            self.event.rounds.create(position=pos, chooser=team, cycle=(pos + 1) // 2, phase='results')
        late, _ = self.add_team('Late')
        Library.objects.create(name='Another', visible=True)
        latest = self.event.rounds.last()
        latest.eligible_teams.set([first, other])
        sixth = start_round(self.event, latest)
        seventh = start_round(self.event, sixth)
        self.assertEqual({sixth.chooser, seventh.chooser}, {late, other})

    def test_original_song_cutoff_and_live_duplicate_budget(self):
        from utils.util_party import playback_seconds
        self.assertEqual(playback_seconds(40000, 60, False), 35)
        self.assertEqual(playback_seconds(240000, 60, True), 180)
        self.assertEqual(playback_seconds(240000, 60, True, budget=120), 120)
        self.assertEqual(playback_seconds(240000, 60, False), 60)
