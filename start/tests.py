from unittest.mock import patch

from django.test import TestCase
from django.urls import resolve, reverse

from utils.util_auth import OAUTH_STATE_SESSION_KEY


class PublicStartPageTests(TestCase):
    def test_root_uses_start_view(self):
        match = resolve('/')

        self.assertEqual(match.view_name, 'start')

    def test_start_page_renders(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'start.html')

    def test_opening_and_menu_pages_share_the_artwork_and_sign_in(self):
        opening, menu = self.client.get('/'), self.client.get('/index')
        for page in (opening, menu):
            self.assertContains(page, '<form action="/index" method="post">')
            self.assertContains(page, 'id="myModal"')
            self.assertContains(page, 'data-tape')
        self.assertContains(opening, 'data-home="/index"')
        self.assertContains(opening, 'home-deck')
        self.assertNotContains(menu, 'data-home-intro')

    def test_only_production_moves_to_the_main_address(self):
        for heroku, stage, moves in ((False, False, False), (True, True, False), (True, False, True)):
            with patch('start.views.HEROKU', heroku), patch('start.views.STAGE', stage):
                self.assertEqual(b'data-home-host' in self.client.get('/').content, moves)

    def test_unique_application_home_route_points_to_root(self):
        self.assertEqual(reverse('app_home'), '/')

    @patch(
        'start.views.generate_url',
        return_value='https://accounts.spotify.test/authorize',
    )
    def test_starting_oauth_stores_and_sends_session_state(self, generate_url):
        response = self.client.post('/index', {'blank': ''})

        self.assertRedirects(
            response,
            'https://accounts.spotify.test/authorize',
            fetch_redirect_response=False,
        )
        state = self.client.session[OAUTH_STATE_SESSION_KEY]
        self.assertGreaterEqual(len(state), 32)
        self.assertEqual(generate_url.call_args.kwargs['state'], state)
