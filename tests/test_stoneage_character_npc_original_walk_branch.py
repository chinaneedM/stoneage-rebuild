import unittest
from tools.stoneage_character_npc_original_walk_branch import scan
class OriginalWalkBranchTests(unittest.TestCase):
    def test_exact_address_and_inline_candidates(self):
        seq=[(1,"call   42e190 <__CHAR_getFlg>"),(2,"test   BYTE PTR [eax+0x4bc],0x8"),(3,"mov eax,0x80")]
        r=scan(seq,{0x42e190:"__CHAR_getFlg"})
        self.assertEqual(len(r),2)
        self.assertEqual(r[0]["reasons"],["EXACT_TARGET"])
        self.assertIn("CHARACTER_FLAG_OR_ARRAY_ADDRESS",r[1]["reasons"])
