import unittest
from tools.stoneage_character_npc_missing_graphic_catalog import query
class MissingGraphicCatalogTests(unittest.TestCase):
    def test_namespaces_remain_distinct(self):
        def bm(index,number):return dict(index=str(index),bitmapno=str(number),xoff="0",yoff="0",width="1",height="1",rd_block_sha256="a",attr_sha256="b")
        rows,counts=query([bm(0,1440),bm(1,9)],[dict(map_number="1440",bitmapno="9",adrn_index="1")],
                          [dict(spr_no="1440",index="2",anim_count="1",segment_sha256="c")],{1440,16139})
        self.assertEqual(counts,(2,1,1))
        self.assertEqual(rows["1440"]["resource_alias_candidates"][0]["bitmap"],9)
        self.assertEqual(rows["1440"]["numeric_bitmap_only"][0]["bitmap"],1440)
        self.assertEqual(rows["1440"]["sprite_group_candidates"][0]["index"],2)
        self.assertFalse(rows["1440"]["npc_identity_proven"])
        self.assertEqual(rows["16139"]["resource_alias_candidates"],[])
