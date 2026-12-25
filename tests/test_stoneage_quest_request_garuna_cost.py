from copy import deepcopy
import unittest

from tools import stoneage_quest_request_garuna_cost as cost


class GarunaCostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = cost.load_report()
        cls.summary = cost.verify(cls.data)
        cls.rows = {(n, tag): row for (n, tag, *_), row in
                    zip(cls.data["inputs"], cls.data["observation"]["trials"], strict=True)}

    def test_separate_sites_and_balances(self):
        self.assertEqual(len(self.rows), 40)
        self.assertEqual([r[:4] for r in self.data["sources"]["rows"]], [
            [2, 31103, 16, 8], [5, 31003, 16, 8], [7, 31102, 45, 42], [8, 31002, 45, 21],
            [3, 31205, 12, 11], [6, 31205, 12, 12],
        ])
        self.assertEqual(self.summary["shortfall"], 2901)
        self.assertFalse(any(self.data["limits"].values()))

    def test_threshold_and_unnumbered_response(self):
        for n, (amount, item) in cost.PRICES.items():
            for tag, before in (("low", 99), ("short", amount - 1)):
                row = self.rows[n, tag]
                self.assertEqual((row["gold"], row["writes"], row["requested"]), (before, [], []))
                self.assertTrue(row["reads9"])
            for tag, after in (("exact", 0), ("extra", 1)):
                row = self.rows[n, tag]
                self.assertTrue(row["decline"])
                self.assertEqual([row[k] for k in ("prices", "writes", "requested")],
                                 [[amount], [after], [item]])
                self.assertEqual(row["post"][1], [])
            self.assertEqual(self.rows[n, "zero"], self.rows[n, "exact"])

    def test_capacity_rejection_and_unrefunded_failures_differ(self):
        for n, (_, item) in cost.PRICES.items():
            for tag in ("early", "full"):
                row = self.rows[n, tag]
                self.assertFalse(any(row[k] for k in ("reads9", "writes", "requested")))
            for tag in ("factory", "insert"):
                row = self.rows[n, tag]
                self.assertEqual((row["requested"], row["inserted"], row["writes"]), ([item], [], [0]))
                self.assertEqual(row["post"], self.rows[n, "short"]["post"])
        self.assertEqual(self.summary["charged_no_insertion"], 8)

    def test_replacement_and_duplicate_are_distinct(self):
        for n in (2, 5):
            row = self.rows[n, "held"]
            self.assertEqual((row["gold"], row["inserted"]), (1200, []))
        for n, item in ((7, 2504), (8, 2503)):
            row = self.rows[n, "held"]
            self.assertEqual((row["gold"], row["inserted"]), (0, [8]))
            self.assertEqual(row["post"][0][-2:], [[7, item], [8, item]])

    def test_four_separately_funded_conflicts(self):
        for pair, (buy, swap) in zip(cost.base.CASES, self.data["observation"]["links"], strict=True):
            self.assertEqual(buy["post"][2], list(pair))
            self.assertEqual((buy["gold"], swap["gold"]), (0, 0))
            self.assertEqual((swap["cleared"], swap["deletion_flags"]), ([], [0]))
            self.assertEqual(swap["post"][0], buy["post"][0] + [[8, 2506]])
            self.assertEqual(swap["post"][1:], buy["post"][1:])

    def test_no_invented_refund_consumption_or_earnings(self):
        for index in range(3):
            data = deepcopy(self.data)
            if index == 0:
                data["observation"]["trials"][4]["writes"].append(1200)
            elif index == 1:
                data["observation"]["links"][0][1]["cleared"] = [6, 7]
            else:
                data["limits"]["earned_funds"] = True
            with self.assertRaises(ValueError):
                cost.verify(data)


if __name__ == "__main__":
    unittest.main()
