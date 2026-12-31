"""Read-only track search. Authorization and pick storage belong to callers."""
from dataclasses import dataclass

RESULT_LIMIT = 10


@dataclass(frozen=True)
class Track:
    track_id: str
    title: str
    artist: str
    art: str = ''
    duration_ms: int | None = None


def normalize_query(query):
    return ' '.join(query.split())[:100]


class SpotifyCatalog:
    """Accept an authenticated Spotipy client without owning its credentials."""

    def __init__(self, client):
        self.client = client

    def search(self, query):
        query = normalize_query(query)
        if not query:
            return []
        response = self.client.search(q=query, type='track', limit=RESULT_LIMIT)
        results = {}
        for item in response['tracks']['items']:
            if not item or not item.get('is_playable', True) or not item.get('artists'):
                continue
            uri = item.get('uri')
            if not uri or uri in results:
                continue
            images = (item.get('album') or {}).get('images') or []
            results[uri] = Track(
                uri, item['name'], item['artists'][0]['name'],
                images[0]['url'] if images else '', item.get('duration_ms'),
            )
        return list(results.values())


class SampleCatalog:
    tracks = (
        Track('coast', 'Coast Road', 'Low Tide'),
        Track('orbit', 'Night Orbit', 'Nova Lane'),
        Track('sun', 'Sun on the Dashboard', 'Westbound'),
        Track('neon', 'Neon Signs', 'After Hours'),
        Track('rain', 'Rain on Glass', 'Low Tide'),
        Track('park', 'Park Avenue', 'Daylight Club'),
        Track('miles', 'A Thousand Miles Away', 'June Gray'),
        Track('radio', 'Radio Summer', 'The Satellites'),
    )

    def search(self, query):
        terms = normalize_query(query).casefold().split()
        return [track for track in self.tracks if all(
            term in f'{track.title} {track.artist}'.casefold() for term in terms
        )][:RESULT_LIMIT]

    def resolve(self, track_id):
        return next((track for track in self.tracks if track.track_id == track_id), None)
