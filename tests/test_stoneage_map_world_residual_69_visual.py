from unittest import TestCase
from tools.stoneage_map_world_residual_69_visual import load_seed,select_pixels

class Residual69VisualTests(TestCase):
    def test_seed_scope(self):
        q,refs=load_seed()
        self.assertEqual(len(refs),2524)
        self.assertEqual(len(q["client_rows"])+len(q["server_rows"])+len(q["variants"]),69)
        self.assertEqual({r["path"] for r in q["variants"]},{"extra/147","family/147"})

    def test_later_fallback_only_for_original_absence(self):
        early=[{"alias":1,"status":"strict"},{"alias":2,"status":"ABSENT"},
               {"alias":3,"status":"AMBIGUOUS"}]
        self.assertEqual(select_pixels({1,2,3},early,{1},{3},{2,3}),{2})
        with self.assertRaisesRegex(ValueError,"cannot replace"):
            select_pixels({1,2,3},early,{1},set(),{2,3})
