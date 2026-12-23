import unittest
from tools.stoneage_character_npc_vipshop_native_screen import trace_summary

class VipShopNativeScreenTests(unittest.TestCase):
    def test_bounded_symbol_and_literal_evidence(self):
        funcs=[dict(va=4096,symbol="_NPC_VipshopInit",instructions=[(4096,"push 0x2000"),(4101,"call 3000 <_CHAR_setInt>"),(4106,"ret")]),
               dict(va=8192,symbol="_other",instructions=[(8192,"mov eax,0x2000")])]
        reports,n,refs=trace_summary(funcs,{8192})
        self.assertEqual(len(reports),1)
        self.assertEqual(reports[0]["calls"][0]["target"],"_CHAR_setInt")
        self.assertEqual(n,2)
        self.assertEqual(len(refs),2)
        self.assertEqual(trace_summary([],set()),([],0,[]))
