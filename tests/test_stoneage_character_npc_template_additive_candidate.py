import unittest
from tools.stoneage_character_npc_template_additive_candidate import candidate_rule,candidate_rows
class AdditiveTemplateTests(unittest.TestCase):
    def test_provisional_scope(self):
        self.assertTrue(candidate_rule("npcgen_mugon").initial_overable)
        with self.assertRaises(ValueError):candidate_rule("VipShop")
        with self.assertRaises(ValueError):candidate_rows(dict(rows=[]))
