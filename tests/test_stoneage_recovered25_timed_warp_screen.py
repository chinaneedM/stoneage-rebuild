import unittest
from tools.stoneage_recovered25_timed_warp_screen import screen_disassembly,screen

SAMPLE="""00401000 <_NPC_WarpInit>:
  401000: push 0x4
  401002: call 401100 <_NPC_TimeWarpCheck>
  401007: cmp eax,0x1
  40100a: jne 401020 <_NPC_WarpInit+0x20>
  401020: ret
00401100 <_NPC_TimeWarpCheck>:
  401100: call 401200 <_getLSTime>
  401105: ret
00401200 <_getLSTime>:
  401200: cmp eax,0x80
  401205: ret
"""


class TimedWarpScreenTest(unittest.TestCase):
    def test_static_only_explicit_missing_and_operands(self):
        r=screen_disassembly(SAMPLE)
        self.assertEqual(r["missing_core"],["NPC_WarpWatch","RealTimeToLSTime"])
        self.assertEqual(r["ambiguous_core"],[])
        t=r["core"]["NPC_WarpInit"]
        self.assertEqual(t["direct_calls_or_jumps"],[[0x401002,"call","_NPC_TimeWarpCheck"]])
        self.assertIn([0x40100a,"jne",0x401020],t["branch_targets"])
        self.assertIn([0x401007,"cmp","eax",1],t["immediate_operands"])
        self.assertFalse(r["original_time_gate_semantics_verified"])
        self.assertEqual(r["newly_verified_floor_ids"],[])
        self.assertEqual(r["new_active_edges"],0)

    def test_duplicate_symbol_not_silently_selected(self):
        r=screen_disassembly(SAMPLE+"\n00401300 <NPC_WarpInit>:\n  401300: ret\n")
        self.assertIn("NPC_WarpInit",r["ambiguous_core"])
        self.assertNotIn("NPC_WarpInit",r["core"])

    def test_identity_and_empty_fail_closed(self):
        with self.assertRaisesRegex(ValueError,"fingerprint"):
            screen(b"fake",SAMPLE)
        with self.assertRaisesRegex(ValueError,"empty decoded"):
            screen_disassembly("")


if __name__=="__main__":
    unittest.main()
