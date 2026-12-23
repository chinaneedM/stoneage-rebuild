import unittest
from tools.stoneage_character_npc_generation_default_screen import witnesses
class GenerationDefaultTests(unittest.TestCase):
    def test_bounded_default_store_and_call(self):
        rows=[dict(symbol="_NPC_setDefaultNPCCreate",va=4096,instructions=[(4096,"mov DWORD PTR [eax+0x2c],0x0"),(4100,"ret")]),
              dict(symbol="_NPC_readCreateFile",va=8192,instructions=[(8192,"call 1000 <_NPC_setDefaultNPCCreate>"),(8197,"ret")])]
        r=witnesses(rows)
        self.assertEqual(len(r["initializer"]["offset_2c_store_candidates"]),1)
        self.assertEqual(r["call_sites"][0]["symbol"],"_NPC_readCreateFile")
        self.assertIsNone(witnesses([])["initializer"])
