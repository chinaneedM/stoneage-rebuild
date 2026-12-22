import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_warp_reference import target_status,warp_text,warp_tag

class WarpReferenceTests(unittest.TestCase):
    def test_bounds_are_not_permission(self):
        t=SimpleNamespace(maps={1000:object()},is_valid_position=lambda p:0<=p.x<10 and 0<=p.y<10)
        self.assertEqual(target_status(t,[0,0,0]),"ZERO_SENTINEL_HELD")
        self.assertEqual(target_status(t,[147,1,1]),"AMBIGUOUS_FLOOR_147_HELD")
        self.assertEqual(target_status(t,[555,1,1]),"OUTSIDE_CANONICAL_MAPS")
        self.assertEqual(target_status(t,[1000,10,1]),"OUTSIDE_MAP_BOUNDS")
        self.assertEqual(target_status(t,[1000,-1,1]),"OUTSIDE_MAP_BOUNDS")
        self.assertEqual(target_status(t,[1000,2,3]),"COORDINATE_IN_BOUNDS_ONLY")
        with self.assertRaises(ValueError):target_status(t,[1000,True,3])
    def test_window_does_not_claim_free_passage(self):
        row=dict(indexed=True,sections=[dict(number=1,marker="PLAIN",conditions=(),fields=("FREE","WARP"),targets=[((1000,2,3),"COORDINATE_IN_BOUNDS_ONLY")],source_has_money=False)])
        s=warp_text(row)
        self.assertIn("不代表无条件",s)
        self.assertIn("通行未证",s)
        self.assertIn("不执行此窗口的传送",s)
        self.assertNotEqual(warp_tag(("a",0)),warp_tag(("a",1)))
        row["paid_return_site"]=(1,8)
        self.assertIn("300石币",warp_text(row))
        self.assertNotIn("不执行此窗口的传送",warp_text(row))
if __name__=="__main__":unittest.main()
