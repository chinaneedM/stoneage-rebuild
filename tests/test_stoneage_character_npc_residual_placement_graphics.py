import unittest
from tools.stoneage_character_npc_residual_placement_graphics import fixed_cell,presentation
class ResidualPlacementGraphicTests(unittest.TestCase):
    def test_raw_source_geometry(self):
        self.assertEqual(fixed_cell(dict(floor=1,birth_rect=[2,3,2,3])),(1,2,3))
        self.assertIsNone(fixed_cell(dict(floor=1,birth_rect=[2,3,3,4])))
        self.assertEqual(presentation(dict(graphic=16000,direction=8)),"RAW_DIRECTION_HELD")
