import unittest
from tools.stoneage_map_world_warpman_money_screen import field_summary,compiled_summary

class WarpmanMoneyScreenTest(unittest.TestCase):
    def test_money_fields_distinguish_absent_zero_signed_duplicate_and_unknown(self):
        self.assertEqual(field_summary(b"FREE:LV>0|WARP:2,3,4")["money_field_count"],0)
        self.assertEqual(field_summary(b"MONEY:0")["numeric_money_values"],[0])
        self.assertEqual(field_summary(b"MONEY:-1")["numeric_money_values"],[-1])
        self.assertFalse(field_summary(b"MONEY:1|Money:2")["exact_single_integer_money"])
        self.assertFalse(field_summary(b"MONEY:1a")["exact_single_integer_money"])
        self.assertTrue(field_summary(b"FREE:|MONEY:0")["free_empty"])
    def test_compiled_scope_and_reference_candidates(self):
        a=dict(symbol="_NPC_WarpManTalked",va=16,instructions=[(16,"push 0x1234"),(17,"call 4321 <_CHAR_getInt>")])
        other=dict(symbol="_Shop",va=32,instructions=[(32,"push 0x1234")])
        r=compiled_summary([a,other],{"MONEY":[{"va":0x1234}]})
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]["literal_references"][0]["keys"],["MONEY"])
        self.assertEqual(r[0]["focused_call_count"],1)
        with self.assertRaises(ValueError):compiled_summary([other],{})
    def test_message_shape_keeps_dynamic_cost_distinct_from_plain_refusal(self):
        from tools.stoneage_map_world_warpman_money_screen import message_shape
        r=message_shape(b"FreeMsg:ok|PayMsg:cost %8d floor %4d|# note")
        self.assertEqual(r["free_message"]["count"],1)
        self.assertTrue(r["pay_message"]["contains_percent8d"])
        self.assertTrue(r["pay_message"]["contains_percent4d"])
        self.assertTrue(r["unrecognized_segments"][0]["comment_like"])
        self.assertFalse(message_shape(b"PayMsg:no")["pay_message"]["contains_percent8d"])
if __name__=="__main__":unittest.main()
