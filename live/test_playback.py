from datetime import timedelta
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.utils import timezone

from party.models import Library

from .test_songs import PartyFixture


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class PlaybackTests(PartyFixture, TestCase):
    def control(self, action, client=None):
        return (client or self.client).post(self.host + 'control/', {
            'action': action, 'turn': self.turn.pk,
        })

    def select(self, guest, track):
        self.propose(guest, track)
        guest.post(self.songs, {'action': 'lock', 'result': track})

    def test_two_round_rehearsal(self):
        self.lock_vibe()
        self.select(self.captain, 'coast')
        self.select(self.rival, 'orbit')
        self.assertEqual(self.control('play', self.member).status_code, 404)
        self.assertEqual(self.control('play').status_code, 200)
        self.control('play')
        self.turn.refresh_from_db()
        first, second = self.turn.plays.order_by('position')
        self.assertNotEqual(first.track_id, second.track_id)
        self.assertContains(Client().get(self.tv), first.title)
        self.assertNotContains(Client().get(self.tv), second.title)
        for play in (first, second):
            voters = [self.rival] if play.track_id == 'coast' else [self.captain, self.member]
            own = self.captain if play.track_id == 'coast' else self.rival
            url = self.lobby + f'like/{play.pk}/'
            with patch('django.utils.timezone.now', return_value=play.starts_at + timedelta(seconds=1)):
                self.assertEqual(own.post(url).status_code, 403)
                for voter in voters:
                    for _ in range(2):
                        self.assertEqual(voter.post(url).status_code, 302)
                self.assertEqual(play.likes.count(), len(voters))
            with patch('django.utils.timezone.now', return_value=play.ends_at):
                self.assertEqual(voters[0].post(url).status_code, 403)
        Library.objects.create(name='Rainy day', visible=True)
        with patch('django.utils.timezone.now', return_value=second.ends_at):
            self.control('tick')
            results = self.member.get(self.lobby)
            self.assertContains(results, 'Round results')
            self.assertContains(results, 'Coast Road')
            self.assertContains(results, 'Night Orbit')
            self.control('next')
            self.control('next')
        self.assertEqual(self.event.rounds.count(), 2)
        previous = self.turn
        self.turn = self.event.rounds.last()
        self.assertNotEqual(self.turn.chooser_id, previous.chooser_id)
        self.assertFalse(self.turn.choices.filter(pk=self.vibe.pk).exists())
        self.control('end')
        for client, url in [(self.member, self.lobby), (Client(), self.tv), (self.client, self.host)]:
            page = client.get(url)
            self.assertContains(page, 'Final standings')
            self.assertEqual(page.context['totals'], [('Rock', 2), ('Jazz', 1)])
        self.assertContains(Client().post('/live/join/', {'party_code': self.team.code,
                            'step': 'lookup'}), 'Check your team code')

    def test_timeouts_twosome_and_zero_cumulative_credit(self):
        self.assertTrue(self.turn.deadline)
        with patch('django.utils.timezone.now', return_value=self.turn.deadline):
            self.control('tick')
        self.turn.refresh_from_db()
        self.assertEqual(self.turn.category, self.vibe.display)
        self.propose(self.member)
        self.select(self.rival, 'coast')
        with patch('django.utils.timezone.now', return_value=self.turn.deadline):
            self.assertEqual(self.propose(self.member, 'orbit').status_code, 403)
            self.control('tick')
            self.control('play')
        play = self.turn.plays.get()
        self.assertTrue(play.twosome)
        self.assertLessEqual((play.ends_at - play.starts_at).total_seconds(), 120)
        with patch('django.utils.timezone.now', return_value=play.starts_at):
            for guest in (self.rival, self.captain, self.member):
                self.assertEqual(guest.post(self.lobby + f'like/{play.pk}/').status_code, 403)
        with patch('django.utils.timezone.now', return_value=play.ends_at):
            self.control('tick')
            self.assertEqual(self.client.get(self.host).context['totals'], [('Jazz', 0), ('Rock', 0)])

    def test_empty_round_and_early_end(self):
        self.lock_vibe()
        self.turn.refresh_from_db()
        self.control('play')
        self.assertFalse(self.turn.plays.exists())
        with patch('django.utils.timezone.now', return_value=self.turn.deadline):
            self.control('tick')
            self.assertContains(self.client.get(self.host), 'No songs submitted')
        self.control('end')
        self.assertEqual(self.propose(self.captain).status_code, 403)
        self.assertEqual(self.client.post(self.host).status_code, 403)

    def test_picker_expires_and_no_longer_accepts_queued_songs(self):
        self.lock_vibe()
        self.turn.refresh_from_db()
        self.assertContains(self.member.get(self.songs), 'data-picker-deadline')
        with patch('django.utils.timezone.now', return_value=self.turn.deadline):
            self.assertRedirects(self.member.get(self.songs), self.lobby)
            self.assertEqual(self.propose(self.member).status_code, 403)

    def test_category_uses_team_proposal_at_deadline(self):
        leader = self.captain if self.turn.chooser == self.team else self.rival
        leader.post(self.lobby + f'vibe/{self.turn.pk}/', {
            'action': 'propose', 'category': self.vibe.pk,
        })
        with patch('django.utils.timezone.now', return_value=self.turn.deadline):
            self.control('tick')
        self.turn.refresh_from_db()
        self.assertEqual(self.turn.phase, 'songs')
        self.assertEqual(self.turn.category, 'Road trip')

    def test_rehearsal_windows_and_automatic_playback(self):
        self.assertGreater(self.turn.deadline, timezone.now() + timedelta(minutes=4, seconds=55))
        self.lock_vibe()
        self.turn.refresh_from_db()
        self.assertGreater(self.turn.deadline, timezone.now() + timedelta(minutes=9, seconds=55))
        self.select(self.captain, 'coast')
        self.control('tick')
        self.assertFalse(self.turn.plays.exists())
        self.select(self.rival, 'orbit')
        self.turn.refresh_from_db()
        self.assertEqual(self.turn.phase, 'ready')
        self.assertNotContains(self.client.get(self.host), 'Play the picks')
        self.control('tick')
        self.control('tick')
        self.turn.refresh_from_db()
        self.assertEqual(self.turn.phase, 'playing')
        self.assertEqual(self.turn.plays.count(), 2)

    def test_timeout_plays_proposals_without_a_host_click(self):
        self.lock_vibe()
        self.propose(self.member)
        self.turn.refresh_from_db()
        with patch('django.utils.timezone.now', return_value=self.turn.deadline):
            self.control('tick')
        self.assertEqual(self.turn.plays.get().track_id, 'coast')

    @patch('live.spotify.play')
    def test_automatic_spotify_command_runs_once(self, play):
        self.lock_vibe()
        self.select(self.captain, 'orbit')
        self.select(self.rival, 'orbit')
        self.event.sample = False
        self.event.save(update_fields=['sample'])
        self.control('tick')
        self.control('tick')
        play.assert_called_once_with(self.event, 'orbit')

    @patch('live.spotify.play')
    def test_spotify_rejection_keeps_picks_for_automatic_retry(self, play):
        from spotipy.exceptions import SpotifyException
        self.lock_vibe()
        self.select(self.captain, 'orbit')
        self.select(self.rival, 'coast')
        self.event.sample = False
        self.event.save(update_fields=['sample'])
        play.side_effect = SpotifyException(403, -1, 'Player command failed: Restriction violated')
        response = self.control('tick')
        self.assertEqual(response.status_code, 503)
        self.assertIn('Spotify blocked', response.json()['error'])
        self.assertGreaterEqual(response.json()['retry_after'], 10)
        self.assertFalse(self.turn.plays.exists())
        self.assertEqual(self.turn.songs.filter(selected=True).count(), 2)
        play.side_effect = None
        self.control('tick')
        self.assertEqual(self.turn.plays.count(), 2)

    @patch('live.spotify.play')
    def test_timeout_fallback_is_locked_even_when_spotify_is_unavailable(self, play):
        from .spotify import DeviceUnavailable
        self.lock_vibe()
        self.propose(self.member)
        self.event.sample = False
        self.event.save(update_fields=['sample'])
        self.turn.refresh_from_db()
        play.side_effect = DeviceUnavailable
        with patch('django.utils.timezone.now', return_value=self.turn.deadline):
            self.assertEqual(self.control('tick').status_code, 503)
        self.turn.refresh_from_db()
        self.assertEqual(self.turn.phase, 'ready')
        self.assertTrue(self.turn.songs.get().selected)
        self.assertFalse(self.turn.plays.exists())

    def test_unused_code_never_delays_playback_or_appears_in_totals(self):
        unused = self.event.teams.get(name='')
        self.assertContains(self.client.get(self.host), 'Unused')
        self.assertFalse(self.turn.eligible_teams.filter(pk=unused.pk).exists())
        self.lock_vibe()
        self.select(self.captain, 'orbit')
        self.select(self.rival, 'coast')
        self.control('tick')
        self.assertEqual(self.turn.plays.count(), 2)
        self.control('end')
        self.assertEqual(len(self.client.get(self.host).context['totals']), 2)

    def test_automatic_handoff_shows_next_team_and_previous_results(self):
        self.lock_vibe()
        self.select(self.captain, 'coast')
        self.select(self.rival, 'orbit')
        Library.objects.create(name='Beach', visible=True)
        self.control('tick')
        last = self.turn.plays.last()
        with patch('django.utils.timezone.now', return_value=last.ends_at):
            self.control('tick')
            self.control('tick')
            self.assertEqual(self.event.rounds.count(), 2)
            following = self.event.rounds.last()
            self.assertNotEqual(following.chooser, self.turn.chooser)
            # Vibes close 30% into the music, so a team still choosing gets a random one.
            self.assertEqual(following.phase, 'songs')
            following.phase, following.category = 'vibe', ''
            following.save()
            page = Client().get(self.tv)
            self.assertContains(page, following.chooser.name)
            self.assertContains(page, 'Nominate a vibe on your phone')
            self.assertContains(page, 'Coast Road')
            self.assertNotContains(self.client.get(self.host), 'Start round two')
            chooser = self.captain if following.chooser == self.team else self.rival
            self.assertContains(chooser.get(self.lobby), 'Your team')
            self.assertContains(chooser.get(self.lobby), 'Nominate vibe')
            self.assertContains(chooser.get(self.lobby), 'Beach')
        with patch('django.utils.timezone.now', return_value=following.deadline):
            self.turn = following
            self.control('tick')
        self.turn.refresh_from_db()
        with patch('django.utils.timezone.now', return_value=self.turn.deadline):
            self.control('tick')
            self.control('tick')
        self.assertEqual(self.event.rounds.count(), 2)
        self.assertContains(self.client.get(self.host), 'Finish party')

    def test_empty_round_also_hands_off_to_next_team(self):
        self.lock_vibe()
        Library.objects.create(name='Beach', visible=True)
        self.turn.refresh_from_db()
        with patch('django.utils.timezone.now', return_value=self.turn.deadline):
            self.control('tick')
        self.assertEqual(self.event.rounds.count(), 2)
        self.assertContains(Client().get(self.tv), 'No songs submitted')

    def test_phone_like_can_be_removed_only_during_playback(self):
        self.lock_vibe()
        self.select(self.captain, 'coast')
        self.select(self.rival, 'orbit')
        self.control('tick')
        song = self.turn.plays.first()
        voter = self.rival if song.track_id == 'coast' else self.captain
        url = self.lobby + f'like/{song.pk}/'
        page = voter.get(self.lobby)
        self.assertContains(page, 'fa-regular fa-thumbs-up')
        self.assertContains(page, 'play-bar')
        for _ in range(2):
            voter.post(url, {'liked': '1'})
        self.assertEqual(song.likes.count(), 1)
        self.assertContains(voter.get(self.lobby), 'fa-solid fa-thumbs-up')
        for _ in range(2):
            voter.post(url, {'liked': '0'})
        self.assertFalse(song.likes.exists())
        self.assertContains(voter.get(self.lobby), 'aria-pressed="false"')
        voter.post(url, {'liked': '1'})
        with patch('django.utils.timezone.now', return_value=song.ends_at):
            self.assertEqual(voter.post(url, {'liked': '0'}).status_code, 403)
        self.assertEqual(song.likes.count(), 1)

    @patch('live.spotify.stop')
    @patch('live.spotify.play')
    def test_last_track_continues_through_handoff_and_next_queue_replaces_it(self, play, stop):
        self.lock_vibe()
        self.select(self.captain, 'coast')
        self.select(self.rival, 'coast')
        self.event.sample = False
        self.event.save(update_fields=['sample'])
        Library.objects.create(name='Beach', visible=True)
        self.control('tick')
        last = self.turn.plays.get()
        with patch('django.utils.timezone.now', return_value=last.ends_at):
            self.control('tick')
            stop.assert_not_called()
            self.turn = self.event.rounds.last()
            self.assertEqual(self.turn.position, 2)
            self.control('tick')
            play.assert_called_once_with(self.event, 'coast')
            self.turn.phase = 'songs'
            self.turn.category = 'Beach'
            self.turn.save()
            self.turn.songs.create(team=self.team, proposed_by=self.team.members.first(),
                                   track_id='orbit', title='Orbit', selected=True)
            self.turn.deadline = last.ends_at
            self.turn.save()
            self.control('tick')
            self.assertEqual(play.call_count, 2)
            play.assert_called_with(self.event, 'orbit')
            stop.assert_not_called()
        with patch('django.utils.timezone.now', return_value=self.turn.plays.get().ends_at):
            self.control('tick')
            stop.assert_not_called()
            self.control('end')
            stop.assert_called_once_with(self.event, 'orbit')

    @patch('live.spotify.stop')
    @patch('live.spotify.play')
    def test_end_during_next_vibe_checks_last_commanded_track(self, play, stop):
        self.lock_vibe()
        self.select(self.captain, 'coast')
        self.select(self.rival, 'coast')
        Library.objects.create(name='Beach', visible=True)
        self.event.sample = False
        self.event.save(update_fields=['sample'])
        self.control('tick')
        with patch('django.utils.timezone.now', return_value=self.turn.plays.get().ends_at):
            self.control('tick')
            stop.assert_not_called()
            self.turn = self.event.rounds.last()
            self.control('end')
            stop.assert_called_once_with(self.event, 'coast')

    def test_next_team_can_finish_selection_before_current_queue_ends(self):
        self.lock_vibe()
        beach = Library.objects.create(name='Beach', visible=True)
        self.select(self.captain, 'coast')
        self.assertEqual(self.event.rounds.count(), 1)
        self.select(self.rival, 'orbit')
        following = self.event.rounds.last()
        self.assertEqual(following.position, 2)
        self.assertNotEqual(following.chooser, self.turn.chooser)
        leader = self.captain if following.chooser == self.team else self.rival
        self.assertContains(leader.get(self.lobby), 'Nominate vibe')
        self.control('tick')
        self.control('tick')
        self.assertEqual(self.event.rounds.last().pk, following.pk)
        first, last = self.turn.plays.all()
        page = Client().get(self.tv)
        self.assertContains(page, first.title)
        self.assertContains(page, following.chooser.name)
        self.assertContains(page, 'Nominate a vibe')
        self.assertContains(leader.get(self.lobby), 'data-playing')
        self.assertContains(leader.get(self.lobby), 'Nominate vibe')
        dashboard = self.client.get(self.host)
        self.assertContains(dashboard, following.chooser.name)
        self.assertContains(dashboard, 'Now playing')
        self.assertContains(dashboard, 'Track 1 of 2')
        self.assertContains(dashboard, first.title)
        self.assertNotContains(dashboard, last.title)
        self.assertContains(dashboard, 'Picking ahead · Round 2')
        self.assertContains(dashboard, 'data-track-time')
        for action in ('propose', 'lock'):
            leader.post(self.lobby + f'vibe/{following.pk}/', {'action': action, 'category': beach.pk})
        self.songs = self.lobby + f'songs/{following.pk}/'
        for guest in (self.captain, self.rival):
            self.assertContains(guest.get(self.lobby), 'Find a song')
            self.assertContains(guest.get(self.lobby), 'Beach')
            self.select(guest, 'rain')
        following.refresh_from_db()
        self.assertEqual(following.phase, 'ready')
        self.control('tick')
        self.assertFalse(following.plays.exists())
        page = Client().get(self.tv)
        self.assertContains(page, 'Road trip')
        self.assertContains(page, 'Beach')
        self.assertNotContains(page, following.songs.first().title)
        voter = self.captain if first.track_id == 'orbit' else self.rival
        self.assertEqual(voter.post(self.lobby + f'like/{first.pk}/').status_code, 302)
        self.assertEqual(first.likes.count(), 1)
        with patch('django.utils.timezone.now', return_value=last.ends_at):
            self.control('tick')
            self.control('tick')
            self.turn.refresh_from_db()
            self.assertEqual(self.turn.phase, 'results')
            self.assertEqual(following.plays.get().starts_at, last.ends_at)
            self.assertContains(Client().get(self.tv), 'Fan totals')
            self.assertEqual(voter.post(self.lobby + f'like/{first.pk}/').status_code, 403)

    def test_timeout_also_opens_next_vibe_during_playback(self):
        self.lock_vibe()
        Library.objects.create(name='Beach', visible=True)
        self.propose(self.member)
        self.turn.refresh_from_db()
        with patch('django.utils.timezone.now', return_value=self.turn.deadline):
            self.control('tick')
            self.assertEqual(self.event.rounds.last().position, 2)
            self.assertContains(self.client.get(self.host), 'data-playing')
            self.assertContains(Client().get(self.tv), 'Nominate a vibe')
