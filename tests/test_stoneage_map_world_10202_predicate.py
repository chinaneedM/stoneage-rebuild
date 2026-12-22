import unittest
from tools.stoneage_map_world_10202_gate_replay import single_point, split_one
from tools.stoneage_map_world_10202_predicate import (
    gate_fields, accepted_cases, check_cases, accepted_replies, check_replies,
    accepted_changes, check_changes,
)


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

    def test_exact_thresholds_and_slot_boundaries(self):
        rows = accepted_cases()["rows"]
        check_cases(rows)
        for index, label, key, value in (
                (0, "outside", "passed", 1), (1, "last", "item_reads", []),
                (2, "29", "window", [0, 12, 271]), (2, "30", "passed", 0),
                (2, "positive_fee_control", "work", [])):
            with self.subTest(index=index, label=label, key=key):
                altered = accepted_cases()["rows"]
                altered[index]["cases"][label][key] = value
                with self.assertRaises(ValueError):
                    check_cases(altered)

    def test_bounded_token_fixture(self):
        self.assertEqual(split_one(b"ITEM=2422", b"=", 2), b"2422")
        self.assertEqual(split_one(b"LV>29", b">", 1), b"LV")
        self.assertIsNone(split_one(b"LV>29", b",", 2))
        with self.assertRaises(ValueError):
            split_one(b"ITEM=2422", b"=", 0)

    def test_literal_destination_only(self):
        point = (10204, 2, 6)
        self.assertEqual(single_point(b"10204,2,6", point), point)
        for invalid in (b"10204,2,7", b"10204,02,6", b"10204,2,6;1,2,3", b"", b"10204,-2,6"):
            with self.assertRaises(ValueError):
                single_point(invalid, point)

    def test_cancel_and_confirm_are_distinct(self):
        check_replies(accepted_replies()["responses"])
        for gate, choice, key, value in (
                (0, 0, "events", 1), (1, 0, "requested", [10202, 21, 27]),
                (0, 1, "requested", [10202, 21, 27]), (2, 1, "item_reads", [5]),
                (0, 1, "hits", ["FREE", "DelItem", "WARP"]), (1, 1, "boundary", "__CHAR_DelGold")):
            with self.subTest(gate=gate, choice=choice, key=key):
                rows = accepted_replies()["responses"]
                rows[gate][choice][key] = value
                with self.assertRaises(ValueError):
                    check_replies(rows)

    def test_recheck_and_coordinate_request_are_independent(self):
        check_changes(accepted_changes()["rows"])
        for gate, label, key, value in (
                (0, "empty", "checks", [["_NPC_ActionPassCheck", 1]]),
                (0, "empty", "boundary", "RETURN"), (1, "moved", "item_reads", [5]),
                (1, "moved", "items", []), (2, "29", "actor_reads", []),
                (2, "29", "level", 30), (2, "31", "requested", [10202, 21, 27])):
            with self.subTest(gate=gate, label=label, key=key):
                rows = accepted_changes()["rows"]
                rows[gate]["cases"][label][key] = value
                with self.assertRaises(ValueError):
                    check_changes(rows)
        for rows in (accepted_changes()["rows"][:-1], accepted_changes()["rows"][::-1]):
            with self.assertRaises(ValueError):
                check_changes(rows)
