import unittest
from tools.stoneage_character_npc_held_text_native import trace
class HeldTextNativeTests(unittest.TestCase):
    def test_original_call_evidence(self):
        fn=dict(symbol="_NPC_TownPeopleTalked",va=100,instructions=[(100,"mov eax,0x1234"),(101,"call   200 <_rand>")])
        r=trace(fn,{0x1234})
        self.assertEqual(len(r["sites"]),2)
        self.assertEqual(r["calls"][0]["target"],"_rand")
