import unittest
from tools.stoneage_character_npc_held_text_preview import preview_payload
from tools.stoneage_character_npc_held_text_shapes import shapes

class HeldTextPreviewTests(unittest.TestCase):
    def test_literals_preserved(self):
        for raw,role in [(b"a,,b\n","TownPeople"),(br"line\n%manorid:1%\n","SignBoard"),(br"one\n\q","SignBoard")]:
            body=preview_payload(raw,role,shapes(raw,role))
            self.assertIn("非原版对白执行",body)
            self.assertTrue(body.endswith(raw.decode("cp950").rstrip("\r\n")))
    def test_empty_wrong_role_and_shape_rejected(self):
        for raw,role in [(b"\n","SignBoard"),(b"a","Other"),(b"a\tb","TownPeople")]:
            with self.assertRaises(ValueError):preview_payload(raw,role,shapes(raw,role))
        with self.assertRaises(ValueError):preview_payload(b"abc","TownPeople",shapes(b"x","TownPeople"))
