import unittest
from tools.stoneage_character_npc_generation_new_visual_candidate import material_rows
class NewGenerationVisualTests(unittest.TestCase):
    def test_reject_wrong_receipt(self):
        with self.assertRaises(ValueError):material_rows(dict(requested_rows=89),{})
