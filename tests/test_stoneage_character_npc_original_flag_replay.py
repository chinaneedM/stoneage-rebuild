import unittest
from tools.stoneage_character_npc_original_flag_replay import flag_expected,movement_trace
class OriginalFlagTests(unittest.TestCase):
    def test_original_flag_domain(self):
        self.assertEqual(flag_expected(bytes.fromhex("3f8000"),3),1)
        self.assertEqual(flag_expected(bytes.fromhex("378000"),3),0)
        self.assertEqual(flag_expected(bytes.fromhex("3f8000"),15),1)
        self.assertEqual(flag_expected(bytes.fromhex("3f8000"),17),0)
    def test_movement_entry_is_separate(self):
        f=dict(symbol="_CHAR_walk_move",va=100,instructions=[(100,"call   42e190 <__CHAR_getFlg>")])
        self.assertEqual(movement_trace([f])[0]["sites"][0]["target"],"__CHAR_getFlg")
