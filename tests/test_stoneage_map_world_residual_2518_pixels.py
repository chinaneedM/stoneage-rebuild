from unittest import TestCase
from tools.stoneage_map_world_residual_2518_pixels import scope,patch_refs,floor_screen

class Residual2518Tests(TestCase):
    def test_receipt_scope(self):
        q,wanted=scope()
        self.assertEqual(len(wanted),2518)
        self.assertEqual(len(floor_screen(q,wanted)["client_visual"]),50)
        self.assertEqual(len(floor_screen(q,wanted)["server_visual"]),17)
        self.assertFalse(floor_screen(q,set())["client_visual"])
    def test_never_select_ambiguous_patch(self):
        refs,held=patch_refs([{"alias":1,"candidates":[{"native_index":4}]},
                              {"alias":2,"candidates":[{"native_index":5},{"native_index":6}]}],{1,2})
        self.assertEqual(set(refs),{1})
        self.assertEqual(held[0]["alias"],2)
