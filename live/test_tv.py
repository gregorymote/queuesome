from datetime import timedelta
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.utils import timezone

from .test_songs import PartyFixture


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class DisplayTests(PartyFixture, TestCase):
    def screen(self):
        return Client().get(self.tv, HTTP_X_LIVE_STATE='1')

    def test_deck_and_public_selection_progress(self):
        full = Client().get(self.tv)
        for asset in ('no_reels', 'reel1', 'reel2', 'live-tv'):
            self.assertContains(full, asset)
        self.assertContains(full, 'data-fullscreen')
        self.assertContains(full, 'Round 1')
        self.assertContains(full, '3 listeners')
        self.lock_vibe()
        self.propose(self.member)
        public = self.screen()
        self.assertContains(public, '0 of 2')
        self.assertContains(public, 'data-deadline')
        for private in (self.host, self.team.code, 'Coast Road', 'Sam', 'csrfmiddlewaretoken'):
            self.assertNotContains(public, private)

    def test_playback_rotates_only_completed_results_and_totals(self):
        now = timezone.now()
        self.lock_vibe()
        self.propose(self.captain)
        self.captain.post(self.songs, {'action': 'lock', 'result': 'coast'})
        self.turn.phase = 'results'
        self.turn.save(update_fields=['phase'])
        self.turn.plays.create(position=0, track_id='coast', title='Coast Road',
                               artist='Low Tide', starts_at=now - timedelta(seconds=30), ends_at=now)
        current = self.event.rounds.create(position=2, chooser=self.other, category='Summer',
                                           phase='playing')
        current.plays.create(position=0, track_id='orbit', title='Night Orbit',
                             artist='Nova Lane', starts_at=now, ends_at=now + timedelta(seconds=30))
        current.plays.create(position=1, track_id='rain', title='Rain on Glass',
                             artist='Low Tide', starts_at=now + timedelta(seconds=30),
                             ends_at=now + timedelta(seconds=60))
        with patch('django.utils.timezone.now', return_value=now):
            page = self.screen()
        for text in ('Night Orbit', 'Summer', 'Coast Road', 'Road trip', 'Fan totals',
                     '1 of 2', 'data-playing', 'data-pages'):
            self.assertContains(page, text)
        self.assertNotContains(page, 'Rain on Glass')
        self.assertNotContains(page, 'data-command')

    def test_public_join_qr_hidden_on_loopback_and_contains_no_codes(self):
        self.assertNotContains(Client().get(self.tv, HTTP_HOST='localhost'), 'data:image/svg+xml')
        with self.settings(ALLOWED_HOSTS=['party.example']):
            page = Client().get(self.tv, secure=True, HTTP_HOST='party.example')
        self.assertContains(page, 'data:image/svg+xml')
        self.assertContains(page, 'party.example/live/join/')
        self.assertNotContains(page, self.team.code)

    def test_original_cover_link_and_deck_fallback(self):
        self.turn.phase = 'playing'
        self.turn.save()
        now = timezone.now()
        self.turn.plays.create(
            position=0, track_id='spotify:track:abc', title='Track', artist='Artist',
            art='https://i.scdn.co/image/example', starts_at=now,
            ends_at=now + timedelta(seconds=40),
        )
        page = self.screen()
        self.assertContains(page, 'https://open.spotify.com/track/abc')
        self.assertContains(page, 'https://i.scdn.co/image/example', count=1)
        self.assertContains(page, 'data-cover')
        self.assertContains(page, 'reel1')
        self.assertContains(page, 'reel2')

    @override_settings(ALLOWED_HOSTS=['party.example', 'testserver'])
    def test_join_qr_stays_visible_until_party_ends(self):
        def display():
            return Client().get(self.tv, secure=True, HTTP_HOST='party.example', HTTP_X_LIVE_STATE='1')

        self.lock_vibe()
        for phase in ('songs', 'ready', 'playing', 'results'):
            self.turn.phase = phase
            self.turn.save(update_fields=['phase'])
            with self.subTest(phase=phase):
                page = display()
                self.assertContains(page, 'alt="Scan to join"', count=1)
                self.assertContains(page, 'data:image/svg+xml')
                self.assertNotContains(page, self.team.code)
        self.event.ended = True
        self.event.save(update_fields=['ended'])
        self.assertNotContains(display(), 'data:image/svg+xml')

    @override_settings(ALLOWED_HOSTS=['192.168.1.20'])
    def test_lobby_highlights_join_qr_on_local_network(self):
        self.turn.delete()
        page = Client().get(self.tv, HTTP_HOST='192.168.1.20:8000')
        self.assertContains(page, 'class="qr lobby-qr"')
        self.assertContains(page, 'alt="Scan to join"', count=1)
        self.assertContains(page, '192.168.1.20:8000/live/join/')
