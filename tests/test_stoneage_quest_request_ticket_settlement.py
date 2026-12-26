import unittest
from copy import deepcopy
from unittest.mock import patch

from tools import stoneage_quest_request_ticket_settlement as trial


class SettlementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = trial.report()
        cls.rows = cls.data["trials"]

    def test_tax_reply_is_not_a_settlement_receipt(self):
        self.assertEqual(self.data["counters"], [[4000, 99, 85], [1100, 86, 107]])
        self.assertEqual(len(self.rows), 89)
        self.assertFalse(any(self.data["limits"].values()))
        for row in self.rows:
            if row["tax_return"] is None:
                self.assertEqual((row["calls"], row["slots"], row["result"]), ([], [], 0))
                continue
            calls = row["calls"]
            self.assertEqual(calls[0], ["tax", {200: 80, 400: 160}[row["amount"]], row["tax_return"]])
            self.assertEqual(calls[1][0], "create")
            if row["tax_return"] == 0:
                other, = [r for r in self.rows if r["tax_return"] == 1 and
                          all(r[k] == row[k] for k in ("quantity", "occupied", "before", "fault"))]
                self.assertEqual(calls[1:], other["calls"][1:])
                self.assertEqual((row["slots"], row["after"], row["result"]),
                                 (other["slots"], other["after"], other["result"]))

    def test_six_and_reward_controls(self):
        rows = {r["fault"]: r for r in self.rows if r["quantity"] == 1 and r["occupied"] == 7
                and r["tax_return"] == 1}
        self.assertEqual(set(rows), set(trial.FIRST))
        self.assertEqual(rows["none"]["calls"], [["tax", 80, 1], ["create", 1, 1],
                                                  ["insert", 1, 12], ["notice", 12], ["debit", 200, 1]])
        for fault, result, slots, balance in (("none", 1, [12], 999800), ("no_slot1", 1, [], 999800),
                                              ("debit0", 1, [12], 1000000), ("no_balance", 1, [12], 1000000),
                                              ("create1", 0, [], 1000000)):
            row = rows[fault]
            self.assertEqual((row["result"], row["slots"], row["after"]), (result, slots, balance))
        self.assertEqual(rows["debit0"]["calls"][-1], ["debit", 200, 0])
        self.assertEqual(rows["no_balance"]["calls"][-1], ["debit", 200, 1])

    def test_partial_delivery_and_invalid_slot_responses(self):
        partial = []
        for row in self.rows:
            self.assertTrue(all(5 <= slot < 20 for slot in row["slots"]))
            fault = row["fault"]
            if fault.startswith(("invalid", "insert")):
                ordinal = int(fault[-1])
                value = -1 if fault.startswith("invalid") else 20
                self.assertEqual(row["calls"][-2:], [["insert", ordinal, value], ["retire", ordinal]])
            if fault in ("create2", "insert2", "invalid2"):
                slot = row["occupied"]+5
                self.assertIn(["notice", slot], row["calls"])
                self.assertEqual(row["slots"], [slot])
                self.assertEqual(row["result"], 0)
                self.assertEqual(row["after"], row["before"])
                self.assertNotIn("debit", [op[0] for op in row["calls"]])
                partial.append(row)
        self.assertEqual(len(partial), self.data["returned_zero_partial"])
        self.assertEqual(len(partial), 12)

    def test_effective_count_can_be_smaller_than_requested(self):
        limited = [r for r in self.rows if r["occupied"] == 14 and r["fault"] == "none"]
        self.assertEqual(len(limited), 2)
        for r in limited:
            self.assertEqual((r["quantity"], r["compared"], r["slots"], r["amount"], r["result"]),
                             (2, 1, [19], 200, 1))
        self.assertEqual(self.data["returned_one"], 44)
        self.assertEqual(self.data["returned_one_wrong_quantity"], 20)
        self.assertEqual(self.data["returned_one_unchanged_balance"], 20)
        self.assertEqual(sum(r["result"] and len(r["slots"]) != r["quantity"]
                             and r["before"] == r["after"] for r in self.rows), 4)

    def test_fail_closed_on_changed_input_order_scope_or_trace(self):
        with patch.object(trial, "checked", side_effect=ValueError("absent")), self.assertRaisesRegex(
                ValueError, "absent"):
            trial.report(".")
        with self.assertRaises(ValueError):
            trial._check([self.rows])
        for key, replacement in (("tax_return", False), ("slots", [20]), ("amount", 80),
                                 ("calls", self.rows[0]["calls"][::-1])):
            other = deepcopy(self.rows)
            other[0][key] = replacement
            with self.subTest(field=key), self.assertRaises(ValueError):
                trial._check([self.rows, other])


if __name__ == "__main__":
    unittest.main()
