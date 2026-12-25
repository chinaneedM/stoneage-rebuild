import unittest
from tools.stoneage_character_npc_raw8_floor500_carrier import map_status
class CarrierTests(unittest.TestCase):
    def test_no_unproven_mapping(self):
        self.assertEqual(map_status("a","a",False),"SAME_CARRIER_CLIENT_DAT")
        self.assertEqual(map_status("a","b",True),"SAME_CARRIER_SERVER_CLIENT_PLANES")
        self.assertEqual(map_status("a","b",False),"CARRIER_PLANE_CORRESPONDENCE_HELD")
