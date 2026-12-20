from unittest import TestCase
from tools.stoneage_map_world_tarta_facilities import load

class TartaFacilitiesTests(TestCase):
    def test_guide_points_and_region_extent(self):
        r=load()
        self.assertEqual(r["regional_records"],106)
        self.assertEqual(r["regional_pairs"],28)
        self.assertEqual([x["lines"] for x in r["facilities"]],[[963,964],[953,954],[995,996]])
        self.assertFalse(r["restaurant_exact_forward_config"])
        self.assertTrue(all(not x["historical_directed_edge_proven"] for x in r["facilities"]))
