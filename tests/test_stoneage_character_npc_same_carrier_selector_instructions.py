import unittest
from capstone import Cs,CS_ARCH_X86,CS_MODE_32
from tools.stoneage_character_npc_same_carrier_selector_instructions import candidate_windows
class CandidateTests(unittest.TestCase):
    def test_threshold_and_word_reads(self):
        md=Cs(CS_ARCH_X86,CS_MODE_32);md.detail=True
        # cmp eax,100000; movzx edx,word [ecx]; add ecx,16; ret
        ins=list(md.disasm(bytes.fromhex("3da08601000fb71183c110c3"),0x401000))
        rows,total=candidate_windows(ins)
        self.assertEqual(total,1)
        self.assertEqual(rows[0]["anchor"],0x401000)
        self.assertEqual(rows[0]["score"],2)
