"""Independent assertions on the five linked Q16 windows and controlled failures."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_jaruga as j


class Jaruga(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = j.load_report()
        cls.obs = cls.data["observations"]
        cls.checks = cls.obs["controls"]

    def test_identity_and_closing_flags(self):
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(len(self.checks), 37)
        self.assertEqual(self.data["balance"], 99)
        self.assertEqual([r["selected"][0] for r in self.obs["route"]], [[5,1], [4,1], [1,1], [1,1], [2,1]])
        self.assertEqual([r["post"][1:3] for r in self.obs["route"]],
                         [[[18],[]], [[18,19],[]], [[18,19],[]], [[18],[19]], [[],[18,19]]])

    def test_literal_quantity_does_not_prove_debit(self):
        middle, handoff, last = self.obs["route"][2:]
        self.assertEqual(middle["post"][0], [[5,2466], [6,2463], [7,2464]])
        self.assertEqual(handoff["cleared"], [7,5,6])
        self.assertEqual(handoff["post"][0], [[5,2465]])
        self.assertEqual(last["post"][0], [[5,2465], [6,2467], [7,2484]])
        self.assertFalse(middle["cleared"] or last["cleared"])

    def test_bag_at_each_confirmation_is_different_from_entry_capacity(self):
        loaded = self.obs["loaded"]
        self.assertEqual([len(loaded[str(n)]) for n in range(11, 16)], [5,5,3,2,1])
        self.assertEqual(loaded["12"][-1]["post"][0][-3:], [[17,2465], [18,2467], [19,2484]])
        self.assertEqual(loaded["13"][-1]["post"][1:3], [[18,19],[]])
        self.assertEqual(self.checks["3_space_0"]["inserted"], [5])
        self.assertEqual(self.checks["4_space_0"]["post"][1:3], [[18],[19]])
        partial = self.checks["4_space_1"]
        self.assertEqual(partial["post"][0][-1], [19,2467])
        self.assertEqual(partial["post"][1:3], [[],[18,19]])
        self.assertEqual(self.checks["4_space_2"]["inserted"], [18,19])

    def test_failed_first_or_second_grant(self):
        for fault in ("factory", "insert"):
            debit, first, second = [self.checks[f"{i}_{fault}_{k}"] for i,k in ((3,1),(4,1),(4,2))]
            self.assertEqual(debit["post"], [[], [18], [19], 15, 20])
            self.assertEqual(first["post"][0], [[5,2465]])
            self.assertEqual(second["post"][0], [[5,2465],[6,2467]])
            self.assertEqual(first["post"][1:], second["post"][1:])
            self.assertEqual(second["post"][2], [18,19])

    def test_low_level_missing_item_and_repeat(self):
        self.assertEqual(self.checks["low"]["stop"], "_rand")
        self.assertEqual(self.checks["high"]["post"][1], [18])
        self.assertEqual(self.checks["missing_2463"]["cleared"], [6,5])
        for tag in ("repeat_middle", "repeat_19", "repeat_18", "return_19", "missing_2466", "premature"):
            self.assertFalse(self.checks[tag]["changes"])
        self.assertEqual(self.checks["return_19"]["selected"][0], [3,1])

    def test_mutation_of_carried_bag_or_unsupported_end_rejected(self):
        for key, value in (("cleared", [5]), ("inserted", [6]), ("decline", 1), ("post", [])):
            altered = deepcopy(self.obs["route"])
            altered[-1][key] = value
            with self.assertRaises(ValueError):
                j._check_success(altered, 0)
        with self.assertRaises(ValueError):
            j._check_success(self.obs["loaded"]["13"][:-1], 13)
        altered = deepcopy(self.data)
        altered["observations"]["controls"]["4_space_1"]["inserted"].append(20)
        with self.assertRaises(ValueError):
            j.verify(altered)
