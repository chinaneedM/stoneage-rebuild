import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_overlap_shared_visual import exact_occupants
from tools.stoneage_character_npc_live_visual import LiveVisualGate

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
        current=[reg]
        gate=LiveVisualGate({},lambda:current[0]);gate.shared_appearances={("new",0):("p",(a,))}
        self.assertTrue(gate.allows(("new",0)));self.assertFalse(gate.allows(("absent",0)))
        current[0]=SimpleNamespace(query=lambda p:SimpleNamespace(objects=()))
        self.assertFalse(gate.allows(("new",0)))
        current[0]=reg
        self.assertTrue(gate.allows(("new",0)))
