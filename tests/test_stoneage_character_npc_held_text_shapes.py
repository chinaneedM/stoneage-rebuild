import unittest
from tools.stoneage_character_npc_held_text_shapes import shapes
class HeldTextShapeTests(unittest.TestCase):
    def test_shapes_without_text(self):
        a=shapes(b"abc,%manorid:2%\\nend,","TownPeople")
        self.assertEqual(a["manor_ids"],[2])
        self.assertEqual(a["escaped_newlines"],1)
        self.assertEqual(a["empty_segments"],1)
        self.assertEqual(a["remaining_percent"],0)
        self.assertNotIn("abc",str(a))
        self.assertTrue(shapes(b"\n","SignBoard")["empty_text"])
        self.assertEqual(shapes(b"\x81","SignBoard")["decode"],"HELD")
