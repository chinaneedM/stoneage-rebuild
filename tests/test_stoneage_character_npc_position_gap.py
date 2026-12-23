import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_position_gap import village_matches
from tools.stoneage_singleplayer_domain import MapPosition
class PositionGapTests(unittest.TestCase):
    def test_exact_existing_identity(self):
        p=MapPosition(1000,97,43)
        r=dict(floor=1000,x=97,y=43,graphic=16207,role="TownPeople")
        ref=SimpleNamespace(position=p,graphic_id=16207,name="name",dialogue="text",object_id="existing")
        obj=SimpleNamespace(position=p,object_id="existing",overable=True)
        t=dict(name="name",options=("text",))
        self.assertTrue(village_matches(r,t,ref,obj))
        self.assertFalse(village_matches(dict(r,x=98),t,ref,obj))
        self.assertFalse(village_matches(r,dict(t,options=("other",)),ref,obj))
        obj.object_id="other"
        self.assertFalse(village_matches(r,t,ref,obj))

    def test_suppress_only_exact_legacy_projection(self):
        from tools.stoneage_character_npc_position_gap import suppress_reused_village_references
        a=SimpleNamespace(object_id="a",name="original")
        b=SimpleNamespace(object_id="b",name="other")
        self.assertEqual(suppress_reused_village_references((a,b),None),(a,b))
        pack=SimpleNamespace(reused_village_references=(a,))
        self.assertEqual(suppress_reused_village_references((a,b),pack),(b,))
        with self.assertRaises(ValueError):
            suppress_reused_village_references((SimpleNamespace(object_id="a",name="changed"),),pack)
