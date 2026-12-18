import unittest
from tools.stoneage_recovered25_timed_admission_replay import static_context,fixture_cases,signed

SAMPLE="""00401000 <_NPC_WarpWatch>:
  401000: jmp 401100 <_NPC_WarpWarpCharacter>
00401100 <_NPC_WarpWarpCharacter>:
  401100: call 401200 <_NPC_TimeWarpCheck>
  401105: ret
00401200 <_NPC_TimeWarpCheck>:
  401200: ret
"""


class AdmissionTest(unittest.TestCase):
    def test_direct_calls_and_tail_jump_distinguished(self):
        r,_=static_context(SAMPLE)
        self.assertEqual(r["contexts"]["NPC_WarpWarpCharacter"]["callers"][0]["operation"],"jmp")
        self.assertEqual(r["contexts"]["NPC_TimeWarpCheck"]["callers"][0]["caller"],"_NPC_WarpWarpCharacter")
        self.assertFalse(r["contexts"]["getLSTime"]["resolved"])
        self.assertFalse(r["indirect_calls_resolved"])

    def test_fixture_scope(self):
        rows=list(fixture_cases())
        self.assertEqual(len(rows),120)
        self.assertEqual(len(set(rows)),120)
        self.assertEqual({x[1] for x in rows},{0,1,2,3})
        self.assertEqual(signed(0xffffffff),-1)
        self.assertEqual(signed(3),3)


if __name__=="__main__":
    unittest.main()
