from unittest import TestCase
from tools.stoneage_map_world_floor130_endpoints import components,layout_summary

class Floor130EndpointTests(TestCase):
    def test_cardinal_mask_no_diagonal_or_event_inference(self):
        walk=lambda x,y:(x,y) in {(0,0),(1,0),(2,1)}
        groups,sizes=components(3,2,walk)
        self.assertEqual(sorted(sizes),[1,2])
        self.assertNotEqual(groups[1,0],groups[2,1])
        points={(1,0):{"classic_source"},(1,1):{"dialogue_landing"}}
        server=layout_summary(3,2,walk,points)
        client=layout_summary(3,2,walk,points,[0,3,0,0,0,0])
        self.assertFalse(server["event_plane_present"])
        self.assertIsNone(server["endpoint_rows"][0]["event_low"])
        self.assertEqual(client["endpoint_rows"][0]["event_low"],3)
        self.assertEqual(server["endpoint_rows"][1]["adjacent_walkable"],2)
