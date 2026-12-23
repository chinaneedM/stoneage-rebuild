import unittest
from tools.stoneage_character_npc_transport_placement_preflight import points,disposition
class TransportPlacementTests(unittest.TestCase):
    def test_inclusive_rectangle_and_hold(self):
        self.assertEqual(len(list(points([230,180,525,200]))),6216)
        self.assertEqual(disposition(True,False,False,False,False),"GEOMETRY_CLEAR_ROLE_PENDING")
        self.assertEqual(disposition(True,False,True,True,False),"ACTIVE_WARP_CELL")
        self.assertEqual(disposition(False,False,False,False,False),"OUTSIDE_TOPOLOGY")
