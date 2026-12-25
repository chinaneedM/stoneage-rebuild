"""Level-31 balance controls do not supply the missing items."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_credit as credit


class CreditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = credit.load_report()
        cls.traces = {r[0]: credit.remaining._fields(r) for r in cls.report["rows"]}

    def test_denominator_and_declines(self):
        summary = credit.verify(self.report)
        self.assertEqual(summary, dict(level=31, samples=45, carried_only=8, carried_only_writes=0,
                                       preloaded_credit=23, declines=26, callbacks=116))
        self.assertFalse(any(self.report["limits"].values()))

    def test_boundary_inventory_and_silent_case(self):
        for gold in (99, 299):
            for i in range(4):
                row = self.traces[f"base-{gold}-{i}"]
                self.assertEqual((row["gold"], row["writes"], row["post"]), (gold, [], [[5, 2414]]))
        self.assertEqual(self.traces["single-0"]["post"], [[5, 2414], [6, 2708]])
        for i in (1, 2, 3):
            row = self.traces[f"single-{i}"]
            self.assertEqual((row["gold"], row["post"]), (99, [[5, 2414], [6, 2708 + i]]))

    def test_preserve_physical_slots(self):
        for n in range(2709, 2719):
            self.assertEqual(self.traces[f"only-{n}"]["writes"], [])
            for i in (0, 1):
                r = self.traces[f"both-{n}-{i}"]
                self.assertEqual(r["post"], [[5, 2414], [7 - i, n]])
                self.assertEqual((r["cleared"], r["prices"], r["writes"]), ([6 + i], [1149], [1248]))

    def test_reject_altered_wallet_and_position(self):
        for column, value in (("gold", 300), ("post", [[6, 2414]]), ("check", True)):
            rows = deepcopy(self.report["rows"])
            rows[0][self.report["columns"].index(column)] = value
            with self.assertRaisesRegex(ValueError, "credit trace"):
                credit.collect(rows)
