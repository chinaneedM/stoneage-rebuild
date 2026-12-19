from unittest import TestCase
from tools.stoneage_map_world_999_air_route import reference_sequence

class AirRoute999Tests(TestCase):
    def test_transit_not_terminal(self):
        points=[(1,2,3),(999,10,20),(999,20,30),(2,4,5)]
        r=reference_sequence(points,180,0)
        self.assertEqual(r["forward_indices"],[2,3,4])
        self.assertEqual([x["target"][0] for x in r["cross_floor_effects"]],[999,2])
        self.assertEqual(r["terminal"],[2,4,5])
        self.assertTrue(r["reverse_waiting"])
        self.assertFalse(reference_sequence(points,180,1)["reverse_waiting"])
