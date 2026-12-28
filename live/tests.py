from django.test import Client, TestCase, override_settings


class LiveAccessTests(TestCase):
    @override_settings(QUEUESOME_LIVE_ENABLED=False)
    def test_disabled_live_is_unavailable(self):
        self.assertEqual(self.client.get('/live/').status_code, 404)
        self.assertEqual(self.client.post('/live/').status_code, 404)

    @override_settings(QUEUESOME_LIVE_ENABLED=True)
    def test_host_can_open_setup(self):
        self.assertContains(self.client.get('/live/'), 'Create a party')


@override_settings(QUEUESOME_LIVE_ENABLED=True)
class PartySetupTests(TestCase):
    details = {
        'name': 'Friday friends',
    }

    def create_party(self):
        response = self.client.post('/live/', self.details)
        self.assertEqual(response.status_code, 302)
        return response.url

    def test_host_can_reopen_party(self):
        host_url = self.create_party()
        for value in self.details.values():
            self.assertContains(self.client.get(host_url), value)
        self.assertEqual(Client().get(host_url).status_code, 404)

    def test_setup_only_asks_for_party_name_and_ignores_legacy_fields(self):
        setup = self.client.get('/live/')
        self.assertNotContains(setup, 'first_category')
        self.assertNotContains(setup, 'second_category')
        response = self.client.post('/live/', dict(
            self.details, first_category='Road trips', second_category='Summer songs',
        ))
        host = self.client.get(response.url)
        self.assertNotContains(host, 'Road trips')
        self.assertFalse(host.context['event'].rounds.exists())

    def test_tv_is_read_only_and_does_not_disclose_host_link_or_upcoming_categories(self):
        host_url = self.create_party()
        tv_url = self.client.get(host_url).context['tv_url']
        viewer = Client()
        screen = viewer.get(tv_url)
        self.assertContains(screen, 'Friday friends')
        self.assertNotContains(screen, host_url)
        self.assertNotContains(screen, 'Road trips')
        self.assertEqual(viewer.post(tv_url).status_code, 405)
        with self.settings(QUEUESOME_LIVE_ENABLED=False):
            self.assertEqual(viewer.get(tv_url).status_code, 404)
            self.assertEqual(self.client.get(host_url).status_code, 404)

    def test_returning_host_can_resume_only_their_parties(self):
        first = self.create_party()
        second = self.client.post('/live/', {'name': 'Saturday'}).url
        page = self.client.get('/live/')
        self.assertContains(page, 'Resume hosting')
        self.assertContains(page, first)
        self.assertContains(page, second)
        self.assertNotContains(page, 'id="id_name"')
        self.assertContains(self.client.get('/live/?new=1'), 'id="id_name"')
        self.assertContains(self.client.get('/live/join/'), 'Resume hosting')
        self.assertNotContains(Client().get('/live/'), first)
        self.assertNotContains(Client().get('/live/'), 'Friday friends')

    def test_live_host_does_not_change_traditional_home_pages(self):
        self.create_party()
        for path in ('/', '/index'):
            self.assertNotContains(self.client.get(path), 'Resume hosting')
