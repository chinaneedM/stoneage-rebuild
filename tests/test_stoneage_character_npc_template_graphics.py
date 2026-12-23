import unittest
from tools.stoneage_character_npc_template_graphics import presentation,residual

class TemplateGraphicTests(unittest.TestCase):
    def test_exact_raw_direction_and_graphic(self):
        self.assertEqual(presentation(dict(graphic=100,direction=0)),"EXACT_PAIR")
        self.assertEqual(presentation(dict(graphic=100,direction=8)),"RAW_DIRECTION_HELD")
        self.assertEqual(presentation(dict(graphic=0,direction=0)),"RAW_GRAPHIC_HELD")
        self.assertEqual(presentation(dict(graphic=100,direction=True)),"RAW_DIRECTION_HELD")
        self.assertEqual(residual(dict(issues=["ROLE_UNRESOLVED","NAME_MISSING","TEMPLATE_VARIANT_UNRESOLVED"])),["NAME_MISSING"])
