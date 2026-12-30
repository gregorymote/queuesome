from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.test import Client, TestCase, override_settings

from party.models import Library

from .models import Event
from .test_teams import create_event


class PartyFixture:
    def setUp(self):
        self.host = create_event(self.client)
        self.event = Event.objects.get()
        self.tv = self.client.get(self.host).context['tv_url']
        self.vibe = Library.objects.create(name='Road trip', visible=True)
        self.team, self.captain = self.add_team('Jazz')
        self.member = self.join(self.team, 'Sam')
        self.other, self.rival = self.add_team('Rock')
        self.client.post(self.host)  # An unused code should never count.
        self.client.post(self.host + 'start/')
        self.turn = self.event.rounds.get()
        self.lobby = f'/live/lobby/{self.event.pk}/'
        self.songs = self.lobby + f'songs/{self.turn.pk}/'

    def join(self, team, name):
        guest = Client()
        guest.post('/live/join/', {'party_code': team.code, 'team_name': name, 'user_name': name})
        return guest

    def add_team(self, name):
        self.client.post(self.host)
        team = self.event.teams.latest('pk')
        return team, self.join(team, name)

    def lock_vibe(self):
        leader = self.captain if self.turn.chooser == self.team else self.rival
        for action in ('propose', 'lock'):
            self.assertRedirects(leader.post(self.lobby + f'vibe/{self.turn.pk}/', {
                'action': action, 'category': self.vibe.pk,
            }), self.lobby)

    def propose(self, guest, result='coast'):
        return guest.post(self.songs, {'action': 'propose', 'result': result})


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class SongTests(PartyFixture, TestCase):
    def test_search_and_proposals_require_locked_vibe_and_membership(self):
        self.assertEqual(self.propose(self.member).status_code, 403)
        self.lock_vibe()
        self.assertEqual(Client().get(self.songs).status_code, 404)
        self.assertEqual(self.propose(Client()).status_code, 404)
        self.assertEqual(self.propose(self.member, 'invented').status_code, 400)
        self.assertContains(self.member.get(self.songs, {'search': 'TIDE'}), 'Coast Road')
        self.assertNotContains(self.member.get(self.songs, {'search': 'missing'}), 'Coast Road')
        self.assertContains(self.member.get(self.songs, {'search': 'coast'}), 'Coast Road')
        with self.settings(QUEUESOME_LIVE_ENABLED=False):
            self.assertEqual(self.member.get(self.songs).status_code, 404)

    def test_team_only_proposals_and_final_pick(self):
        self.lock_vibe()
        for _ in range(2):
            self.assertRedirects(self.propose(self.member), self.lobby)
        self.assertContains(self.captain.get(self.lobby), 'Coast Road', count=1)
        self.assertNotContains(self.rival.get(self.lobby), 'Coast Road')
        lock = {'action': 'lock', 'result': 'coast'}
        self.assertEqual(self.member.post(self.songs, lock).status_code, 403)
        self.assertEqual(self.rival.post(self.songs, lock).status_code, 400)
        self.assertRedirects(self.propose(self.captain, 'orbit'), self.lobby)
        self.assertRedirects(self.captain.post(self.songs, lock), self.lobby)
        self.captain.post(self.songs, dict(lock, result='orbit'))
        self.propose(self.member, 'orbit')
        page = self.member.get(self.lobby)
        self.assertContains(page, 'Coast Road')
        self.assertNotContains(page, 'Night Orbit')
        self.assertNotContains(page, 'Find a song')
        self.assertEqual(self.turn.songs.filter(selected=True).count(), 1)

    def test_public_progress_counts_eligible_teams_without_song_details(self):
        screen = Client()
        self.assertContains(screen.get(self.tv), 'Jazz')
        self.assertNotContains(screen.get(self.tv), self.team.code)
        self.lock_vibe()
        _, late = self.add_team('Late')
        self.assertEqual(self.propose(late).status_code, 403)
        self.assertContains(screen.get(self.tv), '0 of 2')
        for count, guest in enumerate((self.captain, self.rival), 1):
            self.propose(guest)
            guest.post(self.songs, {'action': 'lock', 'result': 'coast'})
            for client, url in ((screen, self.tv), (self.client, self.host)):
                page = client.get(url, HTTP_X_LIVE_STATE='1')
                self.assertContains(page, f'{count} of 2')
                self.assertNotContains(page, 'Coast Road')
                self.assertNotContains(page, 'Tide')
        self.assertEqual(self.turn.songs.filter(selected=True).count(), 2)

    def test_stale_round_cannot_accept_picks(self):
        self.lock_vibe()
        self.event.rounds.create(position=2, chooser=self.other)
        self.assertEqual(self.propose(self.member).status_code, 403)

    def test_search_never_writes_catalog_rows(self):
        self.lock_vibe()
        with CaptureQueriesContext(connection) as queries:
            response = self.member.get(self.songs, {'search': 'ROAD'})
        self.assertContains(response, 'Coast Road')
        writes = [q['sql'] for q in queries if q['sql'].startswith(('UPDATE', 'INSERT', 'DELETE'))
                  and 'django_session' not in q['sql']]
        self.assertEqual(writes, [])
        self.assertEqual(self.turn.songs.count(), 0)

    def test_search_works_without_legacy_tour_scripts(self):
        self.lock_vibe()
        page = self.member.get(self.songs)
        self.assertNotContains(page, 'js/enjoyhint')
        self.assertContains(page, 'data-song-search')

    def test_tv_shows_only_joined_teams_before_start(self):
        host = create_event(self.client)
        self.client.post(host)
        event = Event.objects.exclude(pk=self.event.pk).get()
        viewer = Client()
        tv = self.client.get(host).context['tv_url']
        team = event.teams.get()
        self.assertContains(viewer.get(tv), 'Waiting for teams')
        self.join(team, 'Vinyl')
        page = viewer.get(tv, HTTP_X_LIVE_STATE='1')
        self.assertContains(page, 'Vinyl')
        self.assertNotContains(page, 'Jazz')
        self.assertNotContains(page, team.code)

    def test_live_search_and_in_place_team_submission(self):
        self.lock_vibe()
        search = self.member.get(self.songs, {'search': 'coast'}, HTTP_X_LIVE_PICKER='results')
        self.assertContains(search, 'Coast Road')
        self.assertNotContains(search, '<html')
        self.assertNotContains(search, 'Night Orbit')
        data = {'action': 'propose', 'result': 'coast'}
        proposed = self.member.post(self.songs, data, HTTP_X_LIVE_PICKER='team')
        self.assertContains(proposed, 'Coast Road')
        self.assertNotContains(proposed, 'Submit team pick')
        self.assertNotContains(self.rival.get(self.songs, HTTP_X_LIVE_PICKER='team'), 'Coast Road')
        captain = self.captain.get(self.songs, HTTP_X_LIVE_PICKER='team')
        self.assertContains(captain, 'Submit team pick')
        locked = self.captain.post(self.songs, dict(data, action='lock'), HTTP_X_LIVE_PICKER='team')
        self.assertContains(locked, 'Pick submitted')
        self.assertEqual(self.member.get(self.songs, HTTP_X_LIVE_PICKER='results').status_code, 409)

    def test_last_successful_ajax_pick_is_acknowledged(self):
        self.lock_vibe()
        for captain in (self.rival, self.captain):
            self.propose(captain)
            response = captain.post(self.songs, {'action': 'lock', 'result': 'coast'},
                                    HTTP_X_LIVE_PICKER='team')
            self.assertContains(response, 'Pick submitted')

    def test_one_song_per_member_with_distinct_proposal_and_submission(self):
        self.lock_vibe()
        picker = self.member.get(self.songs)
        self.assertContains(picker, 'Propose song', count=1)
        self.assertContains(picker, 'type="radio"')
        for track in ('coast', 'coast', 'orbit'):
            self.propose(self.member, track)
        self.assertEqual(list(self.turn.songs.values_list('track_id', flat=True)), ['coast'])
        member = self.member.get(self.lobby)
        self.assertContains(member, 'Your proposal')
        self.assertNotContains(member, 'Find a song')
        self.assertNotContains(member, 'Submit team pick')
        self.propose(self.captain, 'orbit')
        page = self.captain.get(self.lobby)
        self.assertContains(page, 'Submit team pick', count=1)
        self.assertContains(page, 'type="radio"', count=2)
        self.assertFalse(self.turn.songs.filter(selected=True).exists())
        self.captain.post(self.songs, {'action': 'lock', 'result': 'coast'})
        page = self.member.get(self.lobby)
        self.assertContains(page, 'Pick submitted')
        self.assertContains(page, 'Coast Road')
        self.assertNotContains(page, 'Night Orbit')

    def test_replaying_with_a_new_track_cannot_add_a_second_proposal(self):
        self.lock_vibe()
        self.propose(self.member, 'coast')
        self.propose(self.member, 'orbit')
        self.assertEqual(self.turn.songs.count(), 1)
        self.assertEqual(self.turn.songs.get().track_id, 'coast')
        self.assertEqual(self.propose(self.captain, 'coast').status_code, 400)
        self.propose(self.captain, 'orbit')
        self.assertEqual(self.turn.songs.count(), 2)
