from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.db import connections
from django.test import Client, TestCase, TransactionTestCase, override_settings

from .models import Event


def create_event(client):
    return client.post('/live/', {
        'name': 'Friday friends',
    }).url


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class TeamCodeTests(TestCase):
    def setUp(self):
        self.host_url = create_event(self.client)
        self.event = Event.objects.get()

    def test_only_the_host_can_issue_codes_and_only_by_post(self):
        self.assertEqual(Client().post(self.host_url).status_code, 404)
        self.assertContains(self.client.get(self.host_url), 'Add team')
        self.assertFalse(self.event.teams.exists())
        self.assertRedirects(self.client.post(self.host_url), self.host_url)
        code = self.event.teams.get().code
        self.assertRegex(code, r'^[B-DF-HJ-NP-TV-Z124-9]{4}$')
        host = self.client.get(self.host_url)
        self.assertContains(host, code)
        self.assertNotContains(Client().get(host.context['tv_url']), code)

    def test_code_collision_retries_without_replacing_a_team(self):
        with patch('utils.join_codes.get_code', side_effect=['BCDF', 'BCDF', 'GHJK']):
            for _ in range(2):
                self.assertRedirects(self.client.post(self.host_url), self.host_url)
        self.assertCountEqual(self.event.teams.values_list('code', flat=True), ['BCDF', 'GHJK'])


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class JoiningTests(TestCase):
    def setUp(self):
        self.host_url = create_event(self.client)
        self.client.post(self.host_url)
        self.team = Event.objects.get().teams.get()
        self.guest = Client()
        self.data = {'party_code': self.team.code.lower(), 'user_name': 'Lee'}

    def test_check_code_then_ask_only_for_needed_names(self):
        entry = self.guest.get('/live/join/')
        self.assertNotContains(entry, 'id_user_name')
        self.assertNotContains(entry, 'id_team_name')
        lookup = {'party_code': self.team.code.lower(), 'step': 'lookup'}
        new = self.guest.post('/live/join/', lookup)
        self.assertContains(new, 'Team Name')
        self.assertContains(new, 'Your Name')
        self.assertLess(new.content.index(b'Team Name'), new.content.index(b'Your Name'))
        self.assertNotContains(new, 'first member only')
        self.assertFalse(self.team.members.exists())
        self.guest.post('/live/join/', dict(self.data, team_name='Bass'))
        existing = Client().post('/live/join/', lookup)
        self.assertContains(existing, 'Bass')
        self.assertContains(existing, 'Your Name')
        self.assertNotContains(existing, 'id_team_name')

    def test_first_member_names_team_second_member_joins_without_renaming(self):
        self.assertContains(self.guest.get('/live/join/'), 'Team code')
        self.assertContains(self.guest.post('/live/join/', self.data), 'Name your team')
        self.assertFalse(self.team.members.exists())
        response = self.guest.post('/live/join/', dict(self.data, team_name='Bass'))
        self.assertRedirects(response, response.url)
        second = Client()
        second_data = dict(self.data, user_name='Sam', team_name='Other')
        self.assertRedirects(second.post('/live/join/', second_data), response.url)
        self.assertRedirects(second.post('/live/join/', second_data), response.url)
        self.assertEqual(self.team.members.count(), 2)
        self.assertEqual(self.team.members.get(is_captain=True).name, 'Lee')
        lobby = self.guest.get(response.url)
        for name in ('Bass', 'Lee', 'Sam'):
            self.assertContains(lobby, name)
        self.assertNotContains(lobby, '· Captain')
        self.assertContains(lobby, 'aria-label="Team captain"', count=2)
        self.assertContains(second.get(response.url), 'aria-label="Team captain"', count=1)
        self.assertNotContains(lobby, 'Other')
        self.assertEqual(Client().get(response.url).status_code, 404)
        self.assertContains(self.client.get(self.host_url), 'Bass')

    def test_unknown_code_and_cross_team_join_do_not_create_members(self):
        response = self.guest.post('/live/join/', dict(self.data, party_code='AAAA'))
        self.assertContains(response, 'Check your team code')
        first = self.guest.post('/live/join/', dict(self.data, team_name='Bass'))
        self.client.post(self.host_url)
        other = self.team.event.teams.exclude(pk=self.team.pk).get()
        response = self.guest.post('/live/join/', dict(self.data, party_code=other.code, team_name='Rock'))
        self.assertRedirects(response, first.url)
        self.assertFalse(other.members.exists())

    def test_member_can_join_with_name_only_after_team_is_named(self):
        self.guest.post('/live/join/', dict(self.data, team_name='Bass'))
        self.assertEqual(Client().post('/live/join/', self.data).status_code, 302)
        self.assertEqual(self.team.members.count(), 2)

    def test_disabled_join_is_hidden(self):
        with self.settings(QUEUESOME_LIVE_ENABLED=False):
            self.assertEqual(self.guest.post('/live/join/', self.data).status_code, 404)


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class ConcurrentJoinTests(TransactionTestCase):
    def test_simultaneous_first_joins_assign_one_captain(self):
        url = create_event(self.client)
        self.client.post(url)
        team = Event.objects.get().teams.get()
        ready = Barrier(2)

        def join(name):
            try:
                guest = Client()
                ready.wait(timeout=5)
                return guest.post('/live/join/', {
                    'party_code': team.code, 'user_name': name, 'team_name': name,
                }).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(join, ['Bass', 'Rock'])), [302, 302])
        team.refresh_from_db()
        self.assertEqual(team.members.count(), 2)
        self.assertEqual(team.members.get(is_captain=True).name, team.name)


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class RosterTests(TestCase):
    def test_guest_can_poll_only_their_own_roster(self):
        host = create_event(self.client)
        self.client.post(host)
        team = Event.objects.get().teams.get()
        first = Client()
        data = {'party_code': team.code, 'team_name': 'Bass', 'user_name': 'Lee'}
        lobby = first.post('/live/join/', data).url
        self.assertContains(first.get(lobby), 'data-roster')
        Client().post('/live/join/', dict(data, user_name='<Sam>'))
        fragment = first.get(lobby, HTTP_X_LIVE_STATE='1')
        self.assertContains(fragment, '&lt;Sam&gt;')
        self.assertNotContains(fragment, team.code)
        self.assertNotContains(fragment, '<html')
        self.assertEqual(Client().get(lobby, HTTP_X_LIVE_STATE='1').status_code, 404)


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class TeamManagementTests(TestCase):
    def setUp(self):
        self.host = create_event(self.client)
        self.client.post(self.host, {'label': 'Table 1'})
        self.event = Event.objects.get()
        self.team = self.event.teams.get()
        self.manage = self.host + f'teams/{self.team.pk}/'
        self.captain = Client()
        self.data = {'party_code': self.team.code, 'team_name': 'Bass', 'user_name': 'Lee'}
        self.invite = f'/live/join/?code={self.team.code}&team={self.team.pk}'

    def test_private_labels_and_unused_code_removal(self):
        self.assertContains(self.client.get(self.host), 'Table 1')
        self.assertEqual(Client().post(self.manage, {'action': 'remove'}).status_code, 404)
        self.assertEqual(self.client.get(self.manage).status_code, 405)
        self.assertEqual(self.client.post(self.manage, {'action': 'label', 'label': 'x'*41}).status_code, 400)
        self.client.post(self.manage, {'action': 'label', 'label': 'Patio'})
        self.assertContains(self.client.get(self.host), 'Patio')
        self.client.post(self.manage, {'action': 'remove'})
        self.assertFalse(self.event.teams.exists())
        self.assertContains(Client().get(self.invite), 'Check your team code')

    def test_used_code_can_close_and_reopen_without_deleting_members(self):
        lobby = self.captain.post('/live/join/', self.data).url
        self.assertEqual(self.client.post(self.manage, {'action': 'remove'}).status_code, 409)
        self.client.post(self.manage, {'action': 'close'})
        self.assertContains(Client().get(self.invite), 'Check your team code')
        self.assertNotContains(self.captain.get(lobby), 'data-team-qr')
        self.assertContains(Client().post('/live/join/', self.data), 'Check your team code')
        self.assertEqual(self.team.members.count(), 1)
        self.client.post(self.manage, {'action': 'open'})
        self.assertContains(Client().get(self.invite), 'Your Name')
        self.assertEqual(Client().post('/live/join/', self.data).status_code, 302)

    def test_team_qr_goes_straight_to_name_and_excludes_host_label(self):
        lobby = self.captain.post('/live/join/', self.data).url
        page = self.captain.get(lobby, secure=True)
        self.assertContains(page, 'data-team-qr')
        self.assertContains(page, 'data:image/svg+xml')
        self.assertEqual(page.context['invite_url'], 'https://testserver' + self.invite)
        self.assertNotContains(page, 'Table 1')
        guest = Client()
        scan = guest.get(self.invite)
        self.assertContains(scan, 'Join Bass')
        self.assertContains(scan, 'Your Name')
        self.assertNotContains(scan, 'id_team_name')
        self.assertEqual(self.team.members.count(), 1)
        self.assertRedirects(guest.post('/live/join/', {
            'party_code': self.team.code, 'user_name': 'Sam',
        }), lobby)
        self.assertContains(self.client.get(self.host), '2 members')
        self.event.ended = True
        self.event.save()
        self.assertContains(guest.get(self.invite), 'Check your team code')
        self.assertEqual(self.client.post(self.manage, {'action': 'open'}).status_code, 404)

    def test_emoji_updates_only_the_members_team(self):
        lobby = self.captain.post('/live/join/', self.data).url
        self.assertTrue(self.team.emoji)
        self.assertEqual(Client().post(lobby + 'emoji/', {'emoji': '🔥'}).status_code, 404)
        self.assertEqual(self.captain.post(lobby + 'emoji/', {'emoji': 'bad'}).status_code, 400)
        self.client.post(self.host)
        other = self.event.teams.exclude(pk=self.team.pk).get()
        before = other.emoji
        self.captain.post(lobby + 'emoji/', {'emoji': '🔥', 'team': other.pk})
        other.refresh_from_db()
        self.assertEqual(other.emoji, before)
        host = self.client.get(self.host)
        for response in (host, self.captain.get(lobby, HTTP_X_LIVE_STATE='1'), Client().get(host.context['tv_url'])):
            self.assertContains(response, '🔥')
        self.assertNotContains(Client().get(host.context['tv_url']), 'Table 1')
