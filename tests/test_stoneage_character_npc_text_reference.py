import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_text_reference import simple_text,can_read,reference_tag,expanded_text,choose_text

class TextReferenceTests(unittest.TestCase):
    def test_simple_original_text_only(self):
        self.assertEqual(simple_text(b"hello\r\n",b"name"),("simple_text",("name","hello")))
        for raw in (b"x,y",b"x\\ny",b"x\ny",b"x\x01y"):
            self.assertEqual(simple_text(raw,b"name")[0],"multi_or_control")
        self.assertEqual(simple_text(b"",b"name")[0],"empty")
        self.assertEqual(simple_text(b"\xff",b"name")[0],"decode_held")
    def test_original_role_specific_alternatives(self):
        self.assertEqual(expanded_text(b"one,two\r\n",b"name","TownPeople"),("qualified",("name",("one","two"))))
        self.assertEqual(expanded_text(b"one,two",b"name","SignBoard"),("qualified",("name",("one,two",))))
        for raw in (b"a\\nb",b"%manorid:1%",b"x|y"):
            self.assertEqual(expanded_text(raw,b"name","SignBoard")[0],"escaped_or_dynamic")
        self.assertEqual(expanded_text(b"one,,two",b"name","TownPeople")[0],"empty_or_long_token")
        self.assertEqual(expanded_text(b"x\ny",b"name","TownPeople")[0],"control_or_physical_line")
        row={"text":"one","options":("one","two")}
        self.assertEqual(choose_text(row,choose=lambda values:values[1]),"two")
        self.assertEqual(choose_text({"text":"legacy"}),"legacy")
        with self.assertRaises(ValueError):choose_text(row,choose=lambda values:"invented")

    def test_static_board_linebreaks_only(self):
        self.assertEqual(expanded_text(b"a\\nb\\n",b"name","SignBoard",boards=True),
                         ("linebreak_qualified",("name",("a\nb\n",))))
        for raw in (b"a\\n%manorid:1%",b"a\\n\\q",b"a\\n|b",b"[style x]a\\n"):
            self.assertEqual(expanded_text(raw,b"name","SignBoard",boards=True)[0],"escaped_or_dynamic")
        self.assertEqual(expanded_text(b"a\\nb",b"name","TownPeople",boards=True)[0],"escaped_or_dynamic")
        # CP950 multibyte character ending in 0x5c remains intact.
        label=bytes((0xa5,0x5c)).decode("cp950")
        raw=label.encode("cp950")+b"\\nnext"
        self.assertEqual(expanded_text(raw,b"name","SignBoard",boards=True)[1][1],(label+"\nnext",))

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
