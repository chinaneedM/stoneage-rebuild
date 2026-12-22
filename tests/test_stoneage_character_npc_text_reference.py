import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_text_reference import simple_text,can_read,reference_tag

class TextReferenceTests(unittest.TestCase):
    def test_simple_original_text_only(self):
        self.assertEqual(simple_text(b"hello\r\n",b"name"),("simple_text",("name","hello")))
        for raw in (b"x,y",b"x\\ny",b"x\ny",b"x\x01y"):
            self.assertEqual(simple_text(raw,b"name")[0],"multi_or_control")
        self.assertEqual(simple_text(b"",b"name")[0],"empty")
        self.assertEqual(simple_text(b"\xff",b"name")[0],"decode_held")
    def test_click_requires_visible_adjacent_same_floor(self):
        row=dict(key=("a.create",0),floor=1000,x=3,y=4)
        keys={row["key"]}
        p=lambda f,x,y:SimpleNamespace(floor_id=f,x=x,y=y)
        self.assertTrue(can_read(row,p(1000,2,3),keys))
        for pos in (p(1000,3,4),p(1000,1,4),p(1001,2,3)):
            self.assertFalse(can_read(row,pos,keys))
        self.assertFalse(can_read(row,p(1000,2,3),set()))
        self.assertNotEqual(reference_tag(row["key"]),reference_tag(("a.create",1)))
if __name__=="__main__":unittest.main()
