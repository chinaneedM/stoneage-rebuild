import struct
import unittest
from tools.stoneage_character_npc_graphic_qualification import index_adrn,select_numeric_action

class GraphicsTest(unittest.TestCase):
    def test_distinct_alias_and_bitmap_namespaces(self):
        a=bytearray(80);b=bytearray(80)
        struct.pack_into("<I",a,0,7);struct.pack_into("<I",a,76,16207)
        struct.pack_into("<I",b,0,16207);struct.pack_into("<I",b,76,8)
        aliases,bitmaps=index_adrn(bytes(a+b),{16207})
        self.assertEqual(aliases[16207][0][0],0)
        self.assertEqual(bitmaps[16207][0][0],1)
        with self.assertRaises(ValueError):index_adrn(b"short",{1})
    def test_exact_direction_action_no_fallback(self):
        a={"direction":6,"anim_no":0,"frames":[[7,1,2,0]]}
        self.assertIs(select_numeric_action({"animations":[a]},6),a)
        self.assertIsNone(select_numeric_action({"animations":[a]},5))
        self.assertIsNone(select_numeric_action({"animations":[a,a]},6))
        self.assertIsNone(select_numeric_action({"animations":[dict(a,frames=[[0xffffffff,0,0,0]])]},6))
        self.assertIsNone(select_numeric_action({"animations":[dict(a,anim_no=1)]},6))
if __name__=="__main__":unittest.main()
