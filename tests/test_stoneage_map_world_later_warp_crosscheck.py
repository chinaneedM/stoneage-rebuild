from unittest import TestCase
from tools.stoneage_map_world_later_warp_crosscheck import parse, compare

class WarpCrosscheckTests(TestCase):
    def test_exact_geometry_and_config_are_separate(self):
        old=parse(b"NONE:NULL:600,1,2:601,3,4:NULL\nNONE:M:600,2,2:601,3,4:NULL")
        later=parse(b"NONE:NULL:600,1,2:601,3,4:NULL\nNONE:NULL:600,2,2:601,3,4:NULL\nNONE:NULL:601,3,4:600,1,2:NULL")
        rows=compare(old,later,{600})
        self.assertEqual(rows[0]["original_exact_config_lines"],[1])
        self.assertEqual(rows[1]["original_exact_config_lines"],[])
        self.assertEqual(rows[1]["original_same_geometry_lines"],[2])
        self.assertFalse(rows[2]["original_same_geometry_lines"])
        self.assertTrue(rows[0]["later_reverse_geometry_present"])
        self.assertFalse(rows[0]["both_endpoints_exact_later_layouts"])

    def test_malformed_source_refused(self):
        with self.assertRaises(ValueError):parse(b"NONE:NULL:600,1:601,3,4:NULL")
