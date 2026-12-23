import unittest
from tools.stoneage_character_npc_template_interaction_sources import inspect_argument
class TemplateInteractionSourceTests(unittest.TestCase):
    def test_structure_only(self):
        r=inspect_argument(b"COUNT:2|TEXT:original message|opaque")
        self.assertEqual(r["field_counts"],{"COUNT":1,"TEXT":1})
        self.assertEqual(r["numeric_field_counts"],{"COUNT":1})
        self.assertEqual(r["opaque_tokens"],1)
        self.assertNotIn("original message",str(r))
