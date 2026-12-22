import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_visual_layer import NpcVisualPack

class VisualLayerTests(unittest.TestCase):
    def test_canonical_projection_visibility_and_exclusion(self):
        p=object.__new__(NpcVisualPack)
        p.by_floor={1000:[dict(key=("a.create",0),floor=1000,x=97,y=43,index=1,offset=[-23,-84]),
                         dict(key=("b.create",0),floor=1000,x=110,y=43,index=1,offset=[-23,-84])]}
        p.images={"1":{"size":[44,94]}}
        pos=SimpleNamespace(floor_id=1000,x=97,y=43)
        a=p.visible(pos,(95,40,100,50),(960,640))
        self.assertEqual(len(a),1);self.assertEqual(a[0][1:3],(457,236))
        self.assertEqual(p.visible(pos,(95,40,100,50),(960,640),[(1000,97,43)]),[])
        self.assertEqual(p.visible(SimpleNamespace(floor_id=1001,x=97,y=43),(95,40,100,50),(960,640)),[])
if __name__=="__main__":unittest.main()
