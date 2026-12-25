from copy import deepcopy
import unittest

from tools import stoneage_quest_request_jaruga_material as material


class JarugaMaterialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = material.load_report()
        cls.summary = material.verify(cls.report)
        cls.rows = cls.report["observations"]

    def test_all_fourteen_quantity_thresholds_and_reopens(self):
        amounts = (400, 1600, 2400, 3200, 4000, 4800, 5600, 6400, 7200, 8000, 10000, 12000, 16000, 20000)
        for n, value in enumerate(amounts, 1):
            row = self.rows[f"count_{n}"]
            self.assertEqual(row["selected"], [[15 - n, 1]] * 3)
            self.assertEqual(row["prices"], [value])
            self.assertEqual((row["writes"], row["gold"]), ([99 + value], 99 + value))
            self.assertEqual(row["cleared"], [*range(6, 6 + n), 5])
            self.assertTrue(row["decline"])
            self.assertEqual(row["reopen"], [[-1, -1], None, "_rand"])
            self.assertEqual(row["post"][1:], [[], [18, 19], 15, 20])

    def test_quantity_twelve_alone_retains_the_tool_in_three_controls(self):
        self.assertEqual(self.summary["preserved_tool_quantities"], [12])
        for qty in (11, 12, 13):
            row = self.rows[f"tool_{qty}"]
            self.assertEqual(row["gold"], self.rows[f"count_{qty}"]["gold"])
            self.assertEqual(5 in row["cleared"], qty != 12)
            self.assertEqual(row["post"][0], [[5, 2467]] if qty == 12 else [])
            self.assertEqual(row["reopen"][0], [16, 1] if qty == 12 else [-1, -1])

    def test_only_the_full_fourteen_control_has_item_credit(self):
        name, = [tag for tag, r in self.rows.items() if r["requested"]]
        self.assertEqual(name, "count_14")
        row = self.rows[name]
        self.assertEqual((row["requested"], row["inserted"], row["post"][0]), ([2481], [5], [[5, 2481]]))
        self.assertEqual(len(self.report["inputs"][name]), 15)
        self.assertNotIn(2467, self.report["inputs"][name])
        self.assertLessEqual(max(map(len, self.report["inputs"].values())), 15)

    def test_kept_slots_from_the_earlier_handoff(self):
        self.assertEqual(self.summary["carried_capacity"], 11)
        for n in (1, 2, 11):
            row = self.rows[f"carried_{n}"]
            self.assertEqual(self.report["inputs"][f"carried_{n}"], [2465, 2467, 2484, 2478] + [2468] * n)
            self.assertEqual(row["cleared"], [*range(9, 9 + n), 8, 6])
            self.assertEqual(row["post"][0], [[5, 2465], [7, 2484]])
            self.assertEqual(row["gold"], self.rows[f"count_{n}"]["gold"])

    def test_no_credit_for_missing_inputs(self):
        for name in ("token_only", "empty", "material_only", "carried_0"):
            row = self.rows[name]
            self.assertEqual((row["gold"], row["writes"], row["prices"]), (99, [], []))
        self.assertEqual(self.rows["token_only"]["cleared"], [5])
        self.assertEqual(self.rows["material_only"]["selected"], [[0, 1], None])
        self.assertEqual(self.rows["carried_0"]["reopen"], [[16, 1], [0, 12, 234], "return"])

    def test_detects_scope_changes_injected_credits_and_overwritten_slots(self):
        self.assertEqual((self.summary["tiers"], self.summary["inputs"], self.summary["writes"]), (14, 24, 20))
        self.assertFalse(any(self.report["limits"].values()))
        for tag, key, replacement in (("tool_12", "cleared", [5]), ("token_only", "writes", [499]),
                                      ("count_14", "inserted", [19]), ("count_1", "reopen", [[14, 1]])):
            wrong = deepcopy(self.report)
            wrong["observations"][tag][key] = replacement
            with self.assertRaises(ValueError):
                material.verify(wrong)
        wrong = deepcopy(self.report)
        wrong["limits"]["actual_earnings"] = True
        with self.assertRaises(ValueError):
            material.verify(wrong)


if __name__ == "__main__":
    unittest.main()
