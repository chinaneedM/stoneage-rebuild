import unittest
from tools.stoneage_character_npc_template_init_flags import inspect
class InitFlagEvidenceTests(unittest.TestCase):
    def test_flag_call_is_evidence_not_execution(self):
        f=dict(symbol="_NPC_QuizInit",va=100,instructions=[(100,"mov    eax,0x3"),(101,"call   200 <_CHAR_setFlg>"),(102,"call   eax")])
        r=inspect(f)
        self.assertEqual(r["flag_calls"][0]["target"],"_CHAR_setFlg")
        self.assertEqual(r["indirect_calls"][0]["va"],102)
