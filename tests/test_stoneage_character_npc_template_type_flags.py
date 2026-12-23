import unittest
from tools.stoneage_character_npc_template_type_flags import candidate_type
class TemplateTypeTests(unittest.TestCase):
    def test_separate_raw_type(self):
        self.assertEqual(candidate_type(b"100000"),("DECIMAL",100000))
        self.assertEqual(candidate_type(b"SPR_pet001"),("SYMBOLIC_OR_COMPLEX",None))
        self.assertEqual(candidate_type(None),("MISSING",None))
