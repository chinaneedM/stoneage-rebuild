import unittest
from tools.stoneage_character_npc_template_native_screen import trace_summary

class TemplateNativeScreenTests(unittest.TestCase):
    def test_static_evidence_only(self):
        funcs=[dict(symbol="_NPC_copyFunctionSetToChar",va=100,instructions=[(100,"mov    DWORD PTR [eax+0x4],0xffffffff"),(101,"mov    eax,0x1234")])]
        f,refs=trace_summary(funcs,{0x1234})
        self.assertEqual(len(f),1);self.assertEqual(len(f[0]["default_store_candidates"]),1)
        self.assertEqual(refs[0]["va"],101)
