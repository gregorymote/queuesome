from datetime import timedelta
from unittest.mock import Mock, patch

from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from party.models import Library

from . import spotify
from .forms import PartyForm
from .models import Event
from .playback import advance
from .test_songs import PartyFixture
from .timing import music_end
from .vibes import current_round, lock_category, selection_round

PLAYLIST = 'spotify:playlist:37i9dQZF1DXcBWIGoYBM5M'


def at(moment):
    return patch('django.utils.timezone.now', return_value=moment)


class FakeSpotify:
    """A device whose songs end on their own, so silence can be measured."""
    def __init__(self):
        self.log = []
        self.lengths = {}

    def play(self, event, uri):
        self.log.append((timezone.now(), uri, self.lengths.get(uri, 200)))

    def play_playlist(self, event):
        self.log.append((timezone.now(), event.playlist_uri, 10 ** 6))

    def silence(self, until):
        gaps = []
        for (start, uri, length), following in zip(self.log, self.log[1:] + [(until, None, 0)]):
            quiet = (following[0] - start).total_seconds() - length
            if quiet > 0:
                gaps.append((uri, quiet))
        return gaps


@override_settings(QUEUESOME_LIVE_ENABLED=True, LIVE_WORKER_ENABLED=True)
class ContinuousMusicTests(PartyFixture, TestCase):
    def setUp(self):
        super().setUp()
        for i in range(8):
            Library.objects.create(name=f'Pool {i}', visible=True)
        Event.objects.update(sample=False, playlist_uri=PLAYLIST, device_id='room', round_count=6)
        self.event.refresh_from_db()
        self.spotify = FakeSpotify()
        for name in ('play', 'play_playlist'):
            patcher = patch(f'live.spotify.{name}', getattr(self.spotify, name))
            patcher.start()
            self.addCleanup(patcher.stop)

    def pick(self, turn, team, uri, seconds=200, selected=True):
        self.spotify.lengths[uri] = seconds
        turn.songs.create(team=team, proposed_by=team.members.first(), track_id=uri,
                          title=uri, artist='Test', duration_ms=seconds * 1000, selected=selected)

    def due(self, now):
        Event.objects.update(next_tick_at=now)
        self.run_once(now)

    def run_once(self, now):
        with at(now):
            call_command('live_clock', once=True)
        self.event.refresh_from_db()

    def play_first_round(self, now, **length):
        self.turn.phase, self.turn.category = 'songs', 'First'
        self.turn.save()
        for i, team in enumerate((self.team, self.other)):
            self.pick(self.turn, team, f'first-{i}', **length)
        self.due(now)
        self.turn.refresh_from_db()
        self.assertEqual(self.turn.phase, 'playing')
        return selection_round(self.event)

    def test_deadlines_follow_the_music(self):
        now = timezone.now()
        following = self.play_first_round(now)
        # Two 60 second songs. The vibe gets 30% and the songs get the rest.
        self.assertTrue(following.paced)
        self.assertEqual(following.deadline, now + timedelta(seconds=36))
        with at(now + timedelta(seconds=10)):
            lock_category(following, following.choices.first())
        self.assertEqual(following.deadline, now + timedelta(seconds=120))

    def test_opening_uses_the_host_timers(self):
        Event.objects.update(opening_song_minutes=3)
        self.turn.refresh_from_db()
        now = timezone.now()
        with at(now):
            lock_category(self.turn, self.vibe)
        self.assertEqual(self.turn.deadline, now + timedelta(minutes=3))

    def test_early_end_caps_picking_and_late_vibe_gets_a_minute(self):
        for phase in ('vibe', 'songs'):
            with self.subTest(phase=phase):
                self.event.rounds.exclude(pk=self.turn.pk).delete()
                self.turn.songs.all().delete()
                self.turn.plays.all().delete()
                now = timezone.now()
                following = self.play_first_round(now)
                following.phase = phase
                following.deadline = now + timedelta(minutes=5)
                following.save()
                # Music can finish early, for example when songs are skipped.
                end = now + timedelta(seconds=20)
                self.turn.plays.update(ends_at=end, commanded=True)
                self.turn.deadline = end
                self.turn.save()
                self.due(end)
                following.refresh_from_db()
                self.assertEqual(following.deadline, end + timedelta(seconds=15))
                if phase == 'vibe':
                    self.run_once(following.deadline)
                    late = following.deadline
                    following.refresh_from_db()
                    self.assertEqual(following.phase, 'songs')
                    self.assertEqual(following.deadline, late + timedelta(seconds=60))

    def test_last_song_finishes_before_playlist_and_next_round_cuts_in(self):
        now = timezone.now()
        following = self.play_first_round(now)
        self.due(now + timedelta(seconds=60))
        end = now + timedelta(seconds=120)
        following.phase, following.category = 'vibe', ''
        following.deadline = now + timedelta(minutes=9)
        following.save()
        self.due(end)
        following.refresh_from_db()
        following.deadline = now + timedelta(minutes=9)
        following.save()
        natural = now + timedelta(seconds=260)
        self.assertEqual(self.event.gap_music_at, natural)
        with at(end + timedelta(seconds=1)):
            for client, url in ((Client(), self.tv), (self.member, self.lobby), (self.client, self.host)):
                self.assertContains(client.get(url), 'Finishing the last song', count=1)
        self.due(natural - timedelta(seconds=1))
        self.assertEqual(len(self.spotify.log), 2)
        # The worker wakes itself at the end of the song.
        self.assertEqual(self.event.next_tick_at, natural)
        self.run_once(natural)
        self.assertEqual(self.spotify.log[-1][:2], (natural, PLAYLIST))
        with at(natural):
            for client, url in ((Client(), self.tv), (self.member, self.lobby), (self.client, self.host)):
                page = client.get(url)
                self.assertContains(page, 'host’s playlist', count=1)
                self.assertNotContains(page, 'data-like')
        following.phase, following.category = 'songs', 'Second'
        following.deadline = natural + timedelta(seconds=30)
        following.save()
        self.pick(following, self.team, 'second')
        self.due(natural + timedelta(seconds=30))
        self.assertEqual(self.spotify.log[-1][1], 'second')
        self.assertFalse(self.event.playlist_playing)

    def test_playlist_failure_never_blocks_rounds(self):
        now = timezone.now()
        following = self.play_first_round(now, seconds=70)
        following.phase, following.category = 'songs', 'Second'
        following.deadline = now + timedelta(minutes=5)
        following.save()
        self.due(now + timedelta(seconds=60))
        self.due(now + timedelta(seconds=120))
        natural = now + timedelta(seconds=130)
        error = spotify.SpotifyException(404, -1, 'Not found')
        with patch('live.spotify.play_playlist', side_effect=error):
            self.due(natural)
        self.assertIn('playlist', self.event.playback_error)
        self.assertContains(self.client.get(self.host), 'couldn’t open your playlist')
        self.assertEqual(self.event.gap_music_at, natural + timedelta(seconds=60))
        # Picking still closes on time.
        self.assertEqual(self.event.next_tick_at, now + timedelta(seconds=135))
        self.pick(following, self.team, 'second')
        self.pick(following, self.other, 'third')
        self.due(natural + timedelta(seconds=5))
        self.assertIn(self.spotify.log[-1][1], ('second', 'third'))
        self.assertEqual(self.event.playback_error, '')

    def test_six_round_party_has_no_silence_or_repeats(self):
        """One team is always slow, one round is empty and the worker restarts."""
        now = timezone.now()
        self.turn.phase, self.turn.category = 'songs', 'First'
        self.turn.deadline = now
        self.turn.save()
        self.pick(self.turn, self.team, 'r1')
        Event.objects.update(next_tick_at=now)
        picked, ended, restart = {self.turn.pk}, None, 0
        for second in range(0, 2400):
            moment = now + timedelta(seconds=second)
            turn = selection_round(self.event)
            if turn.phase == 'songs' and turn.pk not in picked:
                picked.add(turn.pk)
                if turn.position != 3:
                    self.pick(turn, self.team, f'r{turn.position}', seconds=90 + turn.position)
                    self.pick(turn, self.other, f'slow{turn.position}', selected=False)
            if 70 <= second < 82:
                restart += 1
                continue
            self.run_once(moment)
            if self.event.rounds.filter(phase='results').count() == 6 and ended is None:
                ended = second
            if ended is not None and second > ended + 300:
                break
        self.assertIsNotNone(ended)
        self.assertEqual(restart, 12)
        self.assertEqual(self.event.rounds.count(), 6)
        songs = [uri for _, uri, _ in self.spotify.log if uri != PLAYLIST]
        self.assertEqual(len(songs), len(set(songs)))
        self.assertCountEqual(songs, ['r1'] + [f'{kind}{n}' for n in (2, 4, 5, 6) for kind in ('r', 'slow')])
        self.assertEqual(self.spotify.silence(moment), [])
        self.assertEqual(self.spotify.log[-1][1], PLAYLIST)
        self.assertIsNone(self.event.next_tick_at)
        with patch('live.spotify.stop') as stop:
            self.client.post(self.host + 'control/', {'turn': current_round(self.event).pk, 'action': 'end'})
            stop.assert_called_once_with(self.event, PLAYLIST)

    def test_late_playback_moves_picking_deadlines(self):
        now = timezone.now()
        following = self.play_first_round(now)
        # The second song starts seven seconds late, with 30 seconds left to choose a vibe.
        following.deadline = now + timedelta(seconds=90)
        following.save()
        self.due(now + timedelta(seconds=67))
        following.refresh_from_db()
        self.assertEqual(following.deadline, now + timedelta(seconds=97))
        with at(now + timedelta(seconds=70)):
            lock_category(following, following.choices.first())
        self.assertEqual(following.deadline, now + timedelta(seconds=127))

    def test_delayed_round_start_moves_the_next_song_deadline(self):
        now = timezone.now()
        self.turn.phase, self.turn.category = 'ready', 'First'
        self.turn.save()
        for i, team in enumerate((self.team, self.other)):
            self.pick(self.turn, team, f'first-{i}')
        Event.objects.update(next_tick_at=now)
        with patch('live.spotify.play', side_effect=spotify.DeviceUnavailable):
            self.run_once(now)
        following = selection_round(self.event)
        with at(now):
            lock_category(following, following.choices.first())
            # An unknown host action never starts or replaces music.
            self.assertIsNone(advance(self.event, self.turn, 'next'))
        self.assertEqual(self.spotify.log, [])
        self.run_once(now + timedelta(seconds=10))
        following.refresh_from_db()
        self.assertEqual(following.deadline, now + timedelta(seconds=130))

    def test_no_playlist_leaves_last_song_alone(self):
        Event.objects.update(playlist_uri='')
        now = timezone.now()
        self.play_first_round(now)
        self.due(now + timedelta(seconds=60))
        self.due(now + timedelta(seconds=120))
        self.due(now + timedelta(seconds=300))
        self.assertNotIn(PLAYLIST, [row[1] for row in self.spotify.log])

    def test_twosome_is_a_surprise_until_extra_time(self):
        now = timezone.now()
        self.turn.phase, self.turn.category = 'songs', 'First'
        self.turn.save()
        for team in (self.team, self.other):
            self.pick(self.turn, team, 'same')
        self.due(now)
        play = self.turn.plays.get()
        self.assertEqual(play.ends_at, now + timedelta(seconds=120))
        screens = ((Client(), self.tv), (self.member, self.lobby), (self.client, self.host))
        for seconds, shown in ((59, False), (60, True)):
            with at(now + timedelta(seconds=seconds)):
                self.assertEqual(play.shown_end, now + timedelta(seconds=120 if shown else 60))
                for client, url in screens:
                    check = self.assertContains if shown else self.assertNotContains
                    check(client.get(url), 'Queuesome Twosome')

    def test_host_page_takes_over_from_a_stopped_worker(self):
        now = timezone.now()
        self.play_first_round(now)
        control = {'turn': self.turn.pk, 'action': 'tick'}
        Event.objects.update(next_tick_at=now + timedelta(seconds=60))
        with at(now + timedelta(seconds=65)):
            self.assertContains(self.client.get(self.host), 'data-worker')
            self.client.post(self.host + 'control/', control)
            self.assertEqual(len(self.spotify.log), 1)
        with at(now + timedelta(seconds=80)):
            self.assertNotContains(self.client.get(self.host), 'data-worker')
            self.client.post(self.host + 'control/', control)
        self.assertEqual(len(self.spotify.log), 2)

    def test_music_end_is_empty_without_queued_music(self):
        self.assertIsNone(music_end(self.event, timezone.now()))
        self.event.ended = True
        from .playback import gap_music
        self.assertIsNone(gap_music(self.event, self.turn))

    def test_dashboard_can_drive_the_final_gap_without_a_worker(self):
        now = timezone.now()
        Event.objects.update(next_tick_at=None, gap_music_at=now)
        self.event.refresh_from_db()
        self.event.round_count = 1
        self.turn.phase = 'results'
        self.turn.save()
        self.assertContains(self.client.get(self.host), 'data-gap ')
        advance(self.event, self.turn, 'tick')
        self.assertEqual(self.spotify.log[-1][1], PLAYLIST)


class SpotifyRecoveryTests(TestCase):
    def setUp(self):
        self.event = Event(device_id='room', playlist_uri=PLAYLIST, song_seconds=60)
        self.player = Mock()
        self.player.devices.return_value = {'devices': [{'id': 'room', 'is_active': True}]}
        patcher = patch('live.spotify.client', return_value=self.player)
        patcher.start()
        self.addCleanup(patcher.stop)

    def state(self, uri='song', progress=5000, device='room', playing=True, context=None):
        self.player.current_playback.return_value = {
            'device': {'id': device}, 'is_playing': playing, 'progress_ms': progress,
            'item': {'uri': uri}, 'context': context and {'uri': context},
        }

    def test_accepted_song_is_not_restarted(self):
        self.state()
        spotify.play(self.event, 'song')
        self.player.start_playback.assert_not_called()

    def test_song_starts_when_anything_else_is_happening(self):
        for changes in ({'uri': 'other'}, {'progress': 61000}, {'playing': False}, {'device': 'phone'},
                        {'context': PLAYLIST}):
            with self.subTest(changes):
                self.player.start_playback.reset_mock()
                self.state(**changes)
                spotify.play(self.event, 'song')
                self.player.start_playback.assert_called_once_with(device_id='room', uris=['song'])

    def test_playlist_starts_once(self):
        self.player.current_playback.return_value = None
        spotify.play_playlist(self.event)
        self.player.start_playback.assert_called_once_with(device_id='room', context_uri=PLAYLIST)
        self.state(context=PLAYLIST)
        spotify.play_playlist(self.event)
        self.player.start_playback.assert_called_once()


class SetupFormTests(TestCase):
    def setUp(self):
        Library.objects.create(name='Road trip', visible=True)

    def test_defaults_playlist_links_and_limits(self):
        self.assertEqual([PartyForm()[name].value() for name in PartyForm.TIMES], [60, 5, 10])
        form = PartyForm({'name': 'Friday'})
        self.assertTrue(form.is_valid(), form.errors)
        event = form.save(commit=False)
        self.assertEqual((event.song_seconds, event.opening_vibe_minutes, event.opening_song_minutes,
                          event.playlist_uri), (60, 5, 10, ''))
        link = 'https://open.spotify.com/{}playlist/37i9dQZF1DXcBWIGoYBM5M?si=abc'
        for value in (link.format(''), link.format('intl-de/'), PLAYLIST):
            form = PartyForm({'name': 'Friday', 'song_seconds': 80, 'playlist_uri': value})
            self.assertTrue(form.is_valid(), form.errors)
            self.assertEqual(form.cleaned_data['playlist_uri'], PLAYLIST)
        for bad in ({'playlist_uri': 'https://open.spotify.com/album/37i9dQZF1DXcBWIGoYBM5M'},
                    {'playlist_uri': 'https://evil.example/playlist/37i9dQZF1DXcBWIGoYBM5M'},
                    {'song_seconds': 10}, {'opening_vibe_minutes': 0}):
            self.assertFalse(PartyForm({'name': 'Friday', **bad}).is_valid(), bad)
