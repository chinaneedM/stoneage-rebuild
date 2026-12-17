import unittest
from tools.stoneage_map_world_priority_warpman import screen_plain

class PriorityWarpManTest(unittest.TestCase):
    def test_simple_level_domain(self):
        r=screen_plain(b"FREE:LV>3|WARP:2,4,5|nomal_msg:x|warp_msg:y",(2,4,5),10)
        self.assertEqual(r["status"],"PURE_LEVEL_GATE_CANDIDATE")
        self.assertEqual(r["allowed_level_count"],7)
        self.assertFalse(r["level_one_predicate_only"])
        self.assertTrue(r["ready_for_level_only_gate_replay"])

    def test_empty_fee_unknown_and_nonexact_fail_closed(self):
        for data,status in (
            (b"FREE:|WARP:2,4,5","EMPTY_FREE_NOT_UNCONDITIONAL"),
            (b"FREE:LV>0|MONEY:-1|WARP:2,4,5","MONEY_SEMANTICS_UNRESOLVED"),
            (b"FREE:LV>0x|WARP:2,4,5","UNSUPPORTED_FREE_SYNTAX"),
            (b"FREE:LV>0&ITEM=1|WARP:2,4,5","UNSUPPORTED_FREE_SYNTAX"),
            (b"FREE:LV>0|WARP:2,4,5|NPCPOINT:2,2,2","OTHER_SOURCE_FIELDS_UNRESOLVED"),
            (b"FREE:LV>0|WARP:2,4,5|WARP:2,4,5","AMBIGUOUS_OR_MISSING_FIELDS"),
            (b"FREE:LV>0|WARP:2,4,6","AMBIGUOUS_OR_MISSING_FIELDS"),
            (b"FREE:LV>99|WARP:2,4,5","NO_LEVEL_DOMAIN_WITNESS")):
            with self.subTest(data=data):
                r=screen_plain(data,(2,4,5),10)
                self.assertEqual(r["status"],status)
                self.assertFalse(r["ready_for_level_only_gate_replay"])
if __name__=="__main__":unittest.main()
