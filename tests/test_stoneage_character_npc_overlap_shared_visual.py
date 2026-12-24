import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_overlap_shared_visual import exact_occupants,GroupGate

class SharedAppearanceTests(unittest.TestCase):
    def test_all_exact_sources_required(self):
        a=SimpleNamespace(object_id="a",overable=True);b=SimpleNamespace(object_id="b",overable=True)
        self.assertTrue(exact_occupants((b,a),(a,b)))
        self.assertFalse(exact_occupants((a,),(a,b)))
        self.assertFalse(exact_occupants((a,b,b),(a,b)))
        self.assertFalse(exact_occupants((a,SimpleNamespace(object_id="b",overable=False)),(a,b)))
        self.assertFalse(exact_occupants((),()))
    def test_group_gate_and_original_delegation(self):
        a=SimpleNamespace(object_id="a")
        reg=SimpleNamespace(query=lambda p:SimpleNamespace(objects=(a,)))
        gate=GroupGate(SimpleNamespace(allows=lambda k:k=="old"),reg,{"new":("p",(a,))})
        self.assertTrue(gate.allows("new"));self.assertTrue(gate.allows("old"))
        self.assertFalse(gate.allows("absent"))
        reg.query=lambda p:SimpleNamespace(objects=())
        self.assertFalse(gate.allows("new"))
