import unittest
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
class GenerationReuseCandidateTests(unittest.TestCase):
    def test_reuse_only_exact_pair(self):
        r=dict(key=["a",0],floor=1,point=[2,3],graphic=7,direction=0,role="TownPeople",graphic_status="PAIR_REUSABLE_STRICT")
        p=dict(graphic=7,direction=0,material=dict(kind="STATIC_ADRN",index=5))
        images={"5":{"offset":[-1,-2]}}
        self.assertEqual(visual_row(r,p,images)["offset"],[-1,-2])
        with self.assertRaises(ValueError):visual_row(r,dict(p,direction=1),images)
        with self.assertRaises(ValueError):visual_row(dict(r,graphic_status="PAIR_PREVIOUSLY_HELD"),p,images)
