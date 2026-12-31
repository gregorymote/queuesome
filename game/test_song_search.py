from unittest.mock import Mock

from django.test import SimpleTestCase


class SongSearchTests(SimpleTestCase):
    def test_spotify_results_use_the_same_track_fields_and_skip_unavailable_tracks(self):
        from utils.song_search import SpotifyCatalog

        client = Mock()
        track = {
            'name': 'Stars & Rain', 'artists': [{'name': 'Blue'}],
            'uri': 'spotify:track:123', 'album': {'images': []},
        }
        client.search.return_value = {'tracks': {'items': [
            None, dict(track, is_playable=False), track, track,
        ]}}
        catalog = SpotifyCatalog(client)
        self.assertEqual(catalog.search('  '), [])
        client.search.assert_not_called()
        results = catalog.search('  Stars   & Rain ')
        client.search.assert_called_once_with(q='Stars & Rain', type='track', limit=10)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Stars & Rain')
        self.assertEqual(results[0].artist, 'Blue')
        self.assertEqual(results[0].track_id, 'spotify:track:123')
        self.assertEqual(results[0].art, '')
