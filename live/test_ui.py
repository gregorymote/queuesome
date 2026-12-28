from django.test import TestCase, override_settings

from .test_songs import PartyFixture


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class ParticipantFlowTests(PartyFixture, TestCase):
    def test_shared_vibe_cards_include_description_and_captain_action_first(self):
        self.vibe.description = 'A song for the open road'
        self.vibe.save()
        captain, guest = ((self.captain, self.member) if self.turn.chooser == self.team
                          else (self.rival, self.join(self.other, 'Pat')))
        guest.post(self.lobby + f'vibe/{self.turn.pk}/', {'action': 'propose', 'category': self.vibe.pk})
        page = captain.get(self.lobby)
        self.assertTemplateUsed(page, 'category_styles.html')
        self.assertContains(page, 'A song for the open road')
        self.assertLess(page.content.index(b'Submit team vibe'), page.content.index(b'Nominate vibe'))
        self.assertNotContains(guest.get(self.lobby), 'Submit team vibe')

    def test_search_first_with_preview_and_distinct_team_confirmation(self):
        self.lock_vibe()
        self.propose(self.member)
        page = self.captain.get(self.songs)
        self.assertLess(page.content.index(b'id_search'), page.content.index(b'data-picker-team'))
        self.assertContains(page, 'data-track-preview')
        self.assertContains(page, 'Propose song', count=1)
        self.assertContains(page, 'Submit team pick', count=1)

    def test_team_code_on_invite_and_host_tv_access_above_team_list(self):
        lobby = self.captain.get(self.lobby)
        self.assertContains(lobby, 'data-invite-code')
        self.assertNotContains(self.captain.get(self.lobby, HTTP_X_LIVE_STATE='1'), self.team.code)
        host = self.client.get(self.host)
        self.assertLess(host.content.index(b'Open TV display'), host.content.index(b'data-team-url'))

    def test_host_can_show_team_qr_for_a_new_code_without_public_disclosure(self):
        unused = self.event.teams.get(name='')
        url = self.host + f'teams/{unused.pk}/invite/'
        self.assertEqual(self.member.get(url).status_code, 404)
        page = self.client.get(url)
        self.assertContains(page, 'data:image/svg+xml')
        self.assertContains(page, unused.code)
        self.assertNotContains(self.client.get(self.tv), unused.code)
        unused.closed = True
        unused.save()
        self.assertEqual(self.client.get(url).status_code, 404)
