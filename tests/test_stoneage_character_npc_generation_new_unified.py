import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_generation_new_unified import prepare,accepted
from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned
class NewUnifiedVisualTests(unittest.TestCase):
    def test_old_pack_optional_extension_and_pinned_fixture(self):
        self.assertEqual(prepare(None,SimpleNamespace(),None,None,None,None,None,None)[:3],({},{},{}))
        p=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-NEW-VISUAL-CI-20261223.json","e4d8d14162cb7f267d5a8520cb50fa66ef696bc4")
        self.assertEqual(accepted(p)["candidate_visuals"],63)
        p["result"]["candidate_visuals"]=64
        with self.assertRaises(ValueError):accepted(p)
