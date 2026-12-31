from types import SimpleNamespace

from django.test import TestCase

from party.models import Party, Users
from utils.util_party import get_song_length
from utils.util_user import assign_leader, get_like_total


class TraditionalRulesTests(TestCase):
    def test_original_reset_avoids_last_leader_unless_alone(self):
        party = Party.objects.create()
        last = Users.objects.create(party=party, name='Last', turn='has_picked_last')
        other = Users.objects.create(party=party, name='Other', turn='has_picked')
        assign_leader(party)
        other.refresh_from_db()
        self.assertEqual(other.turn, 'picking')
        other.delete()
        last.turn = 'has_picked_last'
        last.save()
        assign_leader(party)
        last.refresh_from_db()
        self.assertEqual(last.turn, 'picking')

    def test_original_duplicate_timing_and_points(self):
        party = Party.objects.create(time=80)
        owner = Users.objects.create(party=party, name='Owner', hasLiked=True)
        Users.objects.create(party=party, name='Listener', hasLiked=True)
        song = SimpleNamespace(category=SimpleNamespace(party=party), user=owner,
                               duplicate=False, duration=240000)
        self.assertEqual(get_song_length(song), 80)
        self.assertEqual(get_like_total(song), 1)
        Users.objects.create(party=party, name='Skip', hasSkip=True)
        self.assertEqual(get_like_total(song), 0)
        song.duplicate = True
        self.assertEqual(get_song_length(song), 180)
        self.assertEqual(get_like_total(song), 0)
        song.duration = 76000
        self.assertEqual(get_song_length(song), 71)
