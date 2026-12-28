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
        self.assertLessEqual((play.ends_at - play.starts_at).total_seconds(), 30)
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
