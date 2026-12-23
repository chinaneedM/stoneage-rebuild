import unittest
from tools.stoneage_character_npc_default_flag_data import displacements
class DefaultFlagDataTests(unittest.TestCase):
    def test_exact_displacements(self):
        self.assertEqual(displacements("mov eax,DWORD PTR [ebx+0x24]"),{0x24})
        self.assertEqual(displacements("mov eax,0x24"),set())
