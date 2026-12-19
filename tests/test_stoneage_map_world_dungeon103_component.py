from unittest import TestCase
from tools.stoneage_map_world_dungeon103_component import portal_distances

class Dungeon103ComponentTests(TestCase):
    def test_stops_at_another_portal(self):
        portals={(0,0),(2,0),(4,0)}
        got=portal_distances(5,1,(0,0),portals,lambda p,q:True)
        self.assertEqual(got,{(2,0):2})

    def test_directed_route_and_diagonal(self):
        portals={(0,0),(2,2)}
        allowed=lambda p,q:q[0]>p[0] and q[1]>p[1]
        self.assertEqual(portal_distances(3,3,(0,0),portals,allowed),{(2,2):2})
        self.assertEqual(portal_distances(3,3,(2,2),portals,allowed),{})
