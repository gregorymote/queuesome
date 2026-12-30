from django.templatetags.static import static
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

    def test_active_host_separates_playback_teams_and_controls(self):
        page = self.client.get(self.host, HTTP_X_LIVE_STATE='1')
        self.assertContains(page, 'data-host-tabs')
        self.assertContains(page, 'aria-controls="host-now" aria-pressed="true"')
        self.assertContains(page, 'id="host-teams" hidden')
        self.assertContains(page, 'id="host-controls" hidden')
        self.assertContains(page, 'data-confirm')
        self.assertContains(page, self.turn.chooser.name)
        self.assertNotContains(self.member.get(self.lobby), 'data-host-tabs')
        self.assertNotContains(self.client.get(self.tv), 'data-host-tabs')
        self.lock_vibe()
        self.propose(self.captain, 'coast')
        self.captain.post(self.songs, {'action': 'lock', 'result': 'coast'})
        page = self.client.get(self.host)
        self.assertContains(page, '1 of 2 teams submitted')
        self.assertContains(page, 'Rock · Picking')
        self.assertContains(page, 'Jazz · Submitted')
        self.assertNotContains(page, 'Coast Road')

    def test_compact_host_actions_follow_live_readiness(self):
        def refresh():
            return self.client.get(self.host, HTTP_X_LIVE_STATE='1')

        playing = refresh()
        self.assertContains(playing, 'aria-label="Open TV display"')
        self.assertNotContains(playing, 'data-start-party')
        self.event.rounds.all().delete()
        self.event.sample = False
        self.event.save(update_fields=['sample'])
        ready = refresh()
        self.assertContains(ready, 'data-host-actions')
        self.assertContains(ready, 'data-needs-device disabled')
        self.assertContains(ready, 'data-start-party')
        self.assertContains(ready, 'target="_blank"')
        self.event.members.all().delete()
        waiting = refresh()
        self.assertNotContains(waiting, 'data-start-party')
        self.assertContains(waiting, 'aria-label="Open TV display"')
        self.event.ended = True
        self.event.save(update_fields=['ended'])
        self.assertNotContains(refresh(), 'data-host-actions')

    def test_host_adds_teams_below_the_list_and_opens_invites_in_place(self):
        page = self.client.get(self.host)
        html = page.content.decode()
        self.assertGreater(html.index('data-add-team'), html.rindex('</article>'))
        self.assertContains(page, 'Add team')
        self.assertContains(page, 'aria-controls="invite-team"')
        self.assertContains(page, '<dialog id="invite-team"')
        self.assertNotContains(page, '<a data-host-invite')
        self.assertNotContains(page, 'data-team-qr')

    def test_host_can_show_team_qr_for_a_new_code_without_public_disclosure(self):
        unused = self.event.teams.get(name='')
        url = self.host + f'teams/{unused.pk}/invite/'
        self.assertEqual(self.member.get(url).status_code, 404)
        page = self.client.get(url)
        self.assertTemplateUsed(page, 'live/invite.html')
        self.assertNotContains(page, '<main')
        self.assertContains(page, 'data:image/svg+xml')
        self.assertContains(page, unused.code)
        self.assertNotContains(self.client.get(self.tv), unused.code)
        unused.closed = True
        unused.save()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_final_standings_open_on_totals_with_separate_rounds_on_both_phones(self):
        self.turn.phase = 'results'
        self.turn.category = 'Road trip'
        self.turn.save()
        self.event.rounds.create(position=2, chooser=self.other, phase='results', category='Rainy day')
        self.event.ended = True
        self.event.save()
        for client, url in [(self.client, self.host), (self.member, self.lobby)]:
            page = client.get(url)
            self.assertContains(page, static('js/live-pages.js'))
            self.assertContains(page, 'aria-pressed="true">Fan totals')
            for number, title in enumerate(['Road trip', 'Rainy day'], 1):
                self.assertContains(page, f'aria-pressed="false">Round {number}')
                self.assertContains(page, f'id="picks-{number}" hidden')
                self.assertContains(page, title)
            self.assertContains(page, 'data-pages', count=3)
        self.assertNotContains(self.client.get(self.tv), 'data-score-tabs')

    def test_live_titles_use_shared_pan_on_phones_and_tv(self):
        self.lock_vibe()
        for client, url in [(self.member, self.songs), (self.member, self.lobby), (self.client, self.tv)]:
            page = client.get(url)
            self.assertContains(page, static('js/live-titles.js'))
            self.assertContains(page, 'data-pan')
        self.propose(self.captain)
        self.captain.post(self.songs, {'action': 'lock', 'result': 'coast'})
        self.propose(self.rival, 'orbit')
        self.rival.post(self.songs, {'action': 'lock', 'result': 'orbit'})
        self.client.post(self.host + 'control/', {'action': 'tick', 'turn': self.turn.pk})
        for client, url in [(self.member, self.lobby), (self.client, self.tv), (self.client, self.host)]:
            page = client.get(url)
            self.assertContains(page, 'data-playing')
            self.assertContains(page, 'data-pan="song"')
            self.assertContains(page, 'data-pan="vibe"')

    def test_choose_vibe_uses_traditional_centered_card_and_preview(self):
        leader = self.captain if self.turn.chooser == self.team else self.rival
        page = leader.get(self.lobby)
        self.assertContains(page, 'card1 text-center')
        self.assertContains(page, 'class="visually-hidden" type="radio" name="category"')
        self.assertContains(page, 'Change vibe')
