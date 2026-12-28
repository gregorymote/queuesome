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
        self.assertContains(self.client.get(self.host_url), 'Create team code')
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
        for name in ('Bass', 'Lee', 'Sam', 'Captain'):
            self.assertContains(lobby, name)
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
