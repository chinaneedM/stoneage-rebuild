import json,unittest
from tools.stoneage_map_world_regional_transport_frontier import (
    census,turnaround_reference,read_pinned,pinned_json,GEOMETRY,COVERAGE,WARP,TRANSIT,
)
class RegionalTransportFrontierTest(unittest.TestCase):
    def test_roundtrip_vs_oneway(self):
        a=turnaround_reference(16,0,180)
        self.assertEqual(a["forward_point_indices"],list(range(2,17)))
        self.assertEqual(a["reverse_first_index"],15)
        self.assertTrue(a["reverse_waiting_mode"])
        self.assertFalse(turnaround_reference(9,1,180)["reverse_waiting_mode"])
        self.assertFalse(a["native_execution"])
    def test_pinned_frontier(self):
        report=census(read_pinned(GEOMETRY),json.loads(read_pinned(COVERAGE)),
                      pinned_json(WARP),pinned_json(TRANSIT))
        self.assertEqual(len(report["raw_region_floor_ids"]),79)
        self.assertEqual(len(report["warpman_external_ingress"]),13)
        reverse=[p for p in report["airplane_source_and_descendant_fixtures"] if p["reverse_endpoint_candidate"]]
        self.assertEqual(reverse[0]["first"],[5100,43,37])
        self.assertEqual(reverse[0]["last"],[6000,42,84])
        self.assertEqual(reverse[0]["fee"],1000)
        self.assertEqual(report["newly_verified_floor_ids"],[])
        self.assertTrue(all(r["quarantined"] for r in report["quarantined_custom_transman"]))
