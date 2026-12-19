from unittest import TestCase
from tools.stoneage_map_world_cross_version_frontier import audit,classify,token

class CrossVersionFrontierTests(TestCase):
    def test_scope_not_semantic_identity(self):
        self.assertEqual(classify(1,"a",{1:(0,"a")},{2}),"EXACT_CLIENT_BYTES")
        self.assertEqual(classify(1,"b",{1:(0,"a")},{2}),"SAME_TOKEN_DIFFERENT_CLIENT_BYTES")
        self.assertEqual(classify(2,"a",{1:(0,"a")},{2}),"SERVER_ONLY_TOKEN_OVERLAP")
        self.assertEqual(token("map/1214.dat"),1214)
        with self.assertRaises(ValueError):token("map/bgm0.dat")

    def test_pinned_corpora(self):
        r=audit()
        self.assertEqual(r["combined_numeric_reference_union"],1078)
        self.assertEqual(len(r["newly_cataloged_outside_numeric_tokens"]),10)
        self.assertEqual(r["new_runtime_maps"],0)
        self.assertFalse(r["all_deployed_floors_authenticated"])
