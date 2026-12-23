import unittest
from tools.stoneage_character_npc_residual_direction import shape
class ResidualDirectionTests(unittest.TestCase):
    def test_preserve_raw_fields(self):
        self.assertEqual(shape([])["field_status"],"MISSING")
        self.assertEqual(shape([(b"dir",b"46")])["occurrences"][0]["numeric_prefix"],46)
        self.assertFalse(shape([(b"dir",b"4 note")])["occurrences"][0]["complete_integer"])
        self.assertEqual(shape([(b"dir",b"4"),(b"dir",b"6")])["field_status"],"DUPLICATE")
