import unittest
from tools.stoneage_character_npc_transport_visual_candidate import candidate_rows,candidate_rule
class TransportVisualCandidateTests(unittest.TestCase):
    def test_provisional_scope(self):
        self.assertTrue(candidate_rule("Bus").initial_overable)
        self.assertTrue(candidate_rule("Airplane").initial_overable)
        with self.assertRaises(ValueError):candidate_rule("VipShop")
        with self.assertRaises(ValueError):candidate_rows(dict(rows=[]))
