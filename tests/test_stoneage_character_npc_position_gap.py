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
