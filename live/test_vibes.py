from django.test import Client, TestCase, override_settings

from party.models import Library

from .models import Event
from .test_teams import create_event


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class VibeTests(TestCase):
    def setUp(self):
        self.host = create_event(self.client)
        self.event = Event.objects.get()
        self.start = self.host + 'start/'
        self.tv = self.client.get(self.host).context['tv_url']
        self.pick = Library.objects.create(name='Road trips', visible=True)
        self.other = Library.objects.create(name='Beach days', visible=True)

    def add_team(self, name):
        self.client.post(self.host)
        team = self.event.teams.latest('id')
        guest = Client()
        url = guest.post('/live/join/', {
            'user_name': name, 'party_code': team.code, 'team_name': name,
        }).url
        return team, guest, url

    def test_host_only_starts_once_and_unused_codes_are_ineligible(self):
        self.client.post(self.host)
        self.assertEqual(self.client.post(self.start).status_code, 302)
        self.assertFalse(self.event.rounds.exists())
        team, captain, lobby = self.add_team('Bass')
        self.assertEqual(captain.post(self.start).status_code, 404)
        self.assertEqual(self.client.get(self.start).status_code, 405)
        for _ in range(2):
            self.assertRedirects(self.client.post(self.start), self.host)
        self.assertEqual(self.event.rounds.get().chooser, team)
        self.assertContains(captain.get(lobby), 'Curate the Vibe')
        self.assertContains(Client().get(self.tv), 'Bass')

    def test_proposals_private_to_choosing_team_and_captain_locks_once(self):
        teams = [self.add_team('Bass'), self.add_team('Rock')]
        self.client.post(self.start)
        current = self.event.rounds.get()
        teams.sort(key=lambda row: row[0] != current.chooser)
        (team, captain, lobby), (_, outsider, other_lobby) = teams
        teammate = Client()
        teammate.post('/live/join/', {'user_name': 'Kim', 'party_code': team.code})
        url = lobby + f'vibe/{current.pk}/'
        propose = {'action': 'propose', 'category': self.pick.pk}
        lock = dict(propose, action='lock')
        self.assertEqual(outsider.post(url, propose).status_code, 403)
        self.assertEqual(captain.post(url, lock).status_code, 400)
        self.assertRedirects(teammate.post(url, propose), lobby)
        self.assertEqual(teammate.post(url, lock).status_code, 403)
        self.assertNotContains(outsider.get(other_lobby), 'Road trips')
        self.assertNotContains(Client().get(self.tv), 'Road trips')
        self.assertRedirects(captain.post(url, dict(propose, category=self.other.pk)), lobby)
        self.assertRedirects(captain.post(url, lock), lobby)
        captain.post(url, dict(lock, category=self.other.pk))
        for screen in (Client().get(self.tv), outsider.get(other_lobby), self.client.get(self.host)):
            self.assertContains(screen, 'Road trips')
            self.assertNotContains(screen, 'Beach days')

    def test_only_visible_standard_library_choices_are_offered(self):
        _, guest, lobby = self.add_team('Bass')
        hidden = Library.objects.create(name='Hidden')
        special = Library.objects.create(name='Special', special=True, visible=True)
        self.client.post(self.start)
        current = self.event.rounds.get()
        page = guest.get(lobby)
        self.assertContains(page, 'Road trips')
        for entry in (hidden, special):
            self.assertNotContains(page, entry.name)
            response = guest.post(lobby + f'vibe/{current.pk}/', {
                'action': 'propose', 'category': entry.pk,
            })
            self.assertEqual(response.status_code, 400)

    def test_empty_library_leaves_event_in_lobby(self):
        Library.objects.update(visible=False)
        self.add_team('Bass')
        self.assertRedirects(self.client.post(self.start), self.host)
        self.assertFalse(self.event.rounds.exists())
        self.assertContains(self.client.get(self.host), 'No vibes available')

    def test_draw_is_stable_and_limited_to_twelve(self):
        for index in range(15):
            Library.objects.create(name=f'Choice {index}', visible=True)
        _, guest, lobby = self.add_team('Bass')
        self.client.post(self.start)
        first = guest.get(lobby)
        self.assertContains(first, 'name="category"', count=12)
        self.assertEqual(list(first.context['choices']), list(guest.get(lobby).context['choices']))

    def test_each_member_gets_one_nomination_per_round_even_on_replay(self):
        team, captain, lobby = self.add_team('Bass')
        guest = Client()
        guest.post('/live/join/', {'user_name': 'Max', 'party_code': team.code})
        self.client.post(self.start)
        turn = self.event.rounds.get()
        url = lobby + f'vibe/{turn.pk}/'
        first = {'action': 'propose', 'category': self.pick.pk}
        second = dict(first, category=self.other.pk)
        for data in (first, first, second):
            self.assertRedirects(captain.post(url, data), lobby)
        self.assertEqual(list(turn.proposals.all()), [self.pick])
        page = captain.get(lobby)
        self.assertContains(page, 'Your nomination')
        self.assertNotContains(page, 'value="propose"')
        self.assertContains(guest.get(lobby), 'value="propose"')
        guest.post(url, second)
        self.assertCountEqual(turn.proposals.all(), [self.pick, self.other])
        captain.post(url, dict(second, action='lock'))
        turn.refresh_from_db()
        self.assertEqual(turn.category, self.other.display)
        next_turn = self.event.rounds.create(position=2, chooser=team)
        next_turn.choices.add(self.pick)
        captain.post(lobby + f'vibe/{next_turn.pk}/', first)
        self.assertEqual(list(next_turn.proposals.all()), [self.pick])

    def test_vibe_selection_requires_separate_confirmation(self):
        _, captain, lobby = self.add_team('Bass')
        self.client.post(self.start)
        turn = self.event.rounds.get()
        self.assertContains(captain.get(lobby), 'Nominate vibe')
        captain.post(lobby + f'vibe/{turn.pk}/', {'action': 'propose', 'category': self.pick.pk})
        page = captain.get(lobby)
        self.assertContains(page, 'Submit team vibe', count=1)
        self.assertContains(page, 'type="radio"')
        self.assertNotContains(page, 'Nominate vibe')
