import unittest
from tools.stoneage_map_world_10202_predicate import gate_fields


class GateFieldTest(unittest.TestCase):
    def test_negative_one_is_not_a_payment_or_item_action(self):
        raw = b"FREE:ITEM=2422|MONEY:-1|WARP:1,2,3|FreeMsg:abc|PayMsg:def"
        row = gate_fields(raw)
        self.assertEqual((row["money"], row["action_tokens"], row["pay_format"]), ("-1", [], []))
        self.assertFalse(row["quantity_forms"] or row["all_free"])
        self.assertEqual(gate_fields(raw+b"|DelItem:2422")["action_tokens"], ["delitem"])
        self.assertEqual(gate_fields(raw+b"%8d")["pay_format"], ["%8d"])
        self.assertTrue(gate_fields(raw.replace(b"2422", b"2422^1"))["quantity_forms"])
        for invalid in (raw+b"|MONEY:0", raw+b"|PayMsg:x", raw.replace(b"FREE:", b"Other:")):
            with self.assertRaises(ValueError):
                gate_fields(invalid)
