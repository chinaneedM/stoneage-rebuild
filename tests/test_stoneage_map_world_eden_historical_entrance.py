from unittest import TestCase
from tools.stoneage_map_world_eden_historical_entrance import audit

class EdenGuideTests(TestCase):
    def test_exact_and_adjacent_are_not_interchangeable(self):
        r=audit()
        zoo=r["rows"][2]
        self.assertEqual(zoo["exact_in"],[])
        self.assertEqual(zoo["exact_out"],[])
        self.assertEqual({x["line"] for x in zoo["near"]},{673,674})
        self.assertTrue(all(x["distance"]==1 for x in zoo["near"]))
        self.assertEqual(r["rows"][0]["exact_in"],[])
        self.assertEqual(r["rows"][1]["exact_in"],[688])
        self.assertEqual(r["new_active_edges"],0)
