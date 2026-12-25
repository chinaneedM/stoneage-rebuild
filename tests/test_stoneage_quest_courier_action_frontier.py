import unittest
from tools.stoneage_quest_courier_action_frontier import literal_candidates

class ActionFrontier(unittest.TestCase):
    def test_exact_and_case_variant_and_fragment(self):
        raw=b"\x00AddExps\x00ADDEXP\x00prefixDelItem\x00"
        rows=literal_candidates(raw,0x400000,[(".rdata",0,len(raw),0,0)])
        self.assertEqual(len(rows["AddExps"]),1)
        self.assertTrue(rows["AddExps"][0]["exact"])
        self.assertEqual(len(rows["AddExp"]),2)
        self.assertFalse(rows["AddExp"][1]["case_exact"])
        self.assertFalse(rows["DelItem"][0]["exact"])
        self.assertLess(rows["DelItem"][0]["string_va"],rows["DelItem"][0]["va"])
        self.assertNotIn("prefix",repr(rows))

if __name__=="__main__":unittest.main()
