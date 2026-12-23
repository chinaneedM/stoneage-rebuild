import unittest
from tools.stoneage_character_npc_walk_flag_branch_replay import branch_slice
class WalkFlagBranchTests(unittest.TestCase):
    def test_bounded_conditional(self):
        s=[(1,"call   42e190 <__CHAR_getFlg>"),(2,"add    esp,0x10"),(3,"test   eax,eax"),(4,"jne    100 <_CHAR_walk+0x20>")]
        r=branch_slice(s,0);self.assertEqual(r["target"],256);self.assertEqual(r["branch_va"],4)
    def test_no_unbounded_execution(self):
        self.assertEqual(branch_slice([(1,"call 42e190"),(2,"mov DWORD PTR [eax],0x1")],0)["status"],"UNSUPPORTED_PREFIX")
