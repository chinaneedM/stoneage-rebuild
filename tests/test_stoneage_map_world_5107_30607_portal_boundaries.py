from unittest import TestCase
from tools.stoneage_map_world_5107_30607_portal_boundaries import closure,EXPECTED

class PortalBoundaryTests(TestCase):
    def test_directed_closure(self):
        self.assertEqual(closure({1:{2},3:{1}}, {1}),{1,2})
        self.assertEqual(closure({1:{2},2:{1}}, {1}),{1,2})
    def test_original_scope(self):
        self.assertEqual(len(EXPECTED),3)
        self.assertEqual(set(EXPECTED.values()),{(5106,26,4),(30604,20,53)})
