import unittest
from tools.stoneage_character_npc_remaining_text import direct_text

class RemainingTextTests(unittest.TestCase):
    def test_direct_original_alternatives(self):
        status,pair=direct_text("你好,再見".encode("cp950"),"村民".encode("cp950"))
        self.assertEqual(status,"qualified")
        self.assertEqual(pair,("村民",("你好","再見")))

    def test_complex_and_empty_are_not_dialogue(self):
        for raw in (b"file:msg",b"hello|other",b"LV:1",b"hello,EVENT=3",
                    b"hello%4d",b"hello\\n",b"[style x]",b"hello,,bye",b"",b"\x81"):
            with self.subTest(raw=raw):
                self.assertIsNone(direct_text(raw,b"NPC")[1])
        self.assertIsNone(direct_text(b"hi",b"")[1])
