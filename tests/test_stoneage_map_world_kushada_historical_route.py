from unittest import TestCase
from tools.stoneage_map_world_kushada_historical_route import audit

class HistoricalRouteTests(TestCase):
    def test_guide_waypoint_not_landing(self):
        r=audit()
        self.assertEqual(r["entrance"]["inward"],[1463])
        self.assertEqual(r["entrance"]["outward"],[1464])
        self.assertEqual(len(r["points"]),26)
        self.assertEqual(sum(bool(t["same_source_and_next_floor"]) for t in r["transitions"]),8)
        self.assertTrue(all(not t["exact_direct_config"] for t in r["transitions"]))
        self.assertEqual(r["new_active_edges"],0)
