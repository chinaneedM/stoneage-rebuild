import unittest
from tools.stoneage_character_npc_creation_field_trace import direction_sites
class CreationFieldTraceTests(unittest.TestCase):
    def test_exact_literal_reference(self):
        seq=[(100,"mov eax,0x12345"),(101,"mov eax,0x1234"),(102,"call 999 <_atoi>")]
        r=direction_sites(seq,{0x1234})
        self.assertEqual(len(r),1);self.assertEqual(r[0]["va"],101)
