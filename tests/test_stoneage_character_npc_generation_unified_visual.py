import unittest
from tools.stoneage_character_npc_generation_unified_visual import accepted_receipt
from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned

class GenerationUnifiedVisualTests(unittest.TestCase):
    def test_pinned_real_fixture_and_fail_closed(self):
        p=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-REUSE-CI-20261223.json","c18392f8b546aafe109137b964a8807af3cfb503")
        self.assertEqual(accepted_receipt(p)["candidate_visuals"],54)
        p["result"]["temporary_additions"]=12
        with self.assertRaises(ValueError):accepted_receipt(p)
