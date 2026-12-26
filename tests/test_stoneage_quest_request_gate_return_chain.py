import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_return_chain as chain


class ReturnChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = chain.report()
        cls.rows = {r["ref"]: r for r in cls.doc["rows"]}

    def test_one_conditional_pair_per_eligible_entrance(self):
        self.assertEqual((len(self.rows), self.doc["independent_event_inputs"]), (32, 64))
        self.assertEqual(len({r["markers"][1] for r in self.rows.values()}), 31)
        self.assertEqual([k for k, r in self.rows.items() if not r["exact"]], [4261])
        self.assertTrue(set(chain.t.handler.BACK) <= self.rows.keys())
        self.assertFalse(any(self.doc["limits"].values()))

    def test_shared_target_two_sources_three_distinct_markers(self):
        a, b = self.rows[4259], self.rows[4261]
        self.assertEqual((a["start"], b["start"]), ([3000, 112, 80], [3000, 112, 81]))
        for r, origin in ((a, 0), (b, 2)):
            self.assertEqual(r["markers"], [4259, 4260, 4261])
            self.assertEqual(r["role"], 3)
            self.assertEqual(r["forward"], [1, 1, 1, [3020, 4, 12], [origin], [1, 3], 1])
            self.assertEqual(r["reverse"], [1, 1, 1, a["start"], [1], [0, 3], 1])
            self.assertEqual(r["arrival_lists"], [[0], [1, 3], [2]])
            self.assertEqual(r["return_lists"], [[0, 3], [1], [2]])

    def test_each_grid_keeps_its_marker(self):
        for row in self.rows.values():
            for phase, index in (("arrival_lists", 1), ("return_lists", 0)):
                self.assertEqual([v[0] for v in row[phase]], list(range(row["role"])))
                self.assertEqual([i for i, v in enumerate(row[phase]) if row["role"] in v], [index])
            self.assertEqual(row["forward"][:3], [1, 1, 1])
            self.assertEqual(row["reverse"][:3], [1, 1, 1])
            self.assertEqual(row["forward"][-1], 1)
            self.assertEqual(row["reverse"][-1], 1)

    def test_no_invented_field_return(self):
        field = {e.ref for e, *_ in chain.scope._sources()[0] if e.destination[0] == 200}
        self.assertEqual(len(field), 14)
        self.assertTrue({1085, 1086} <= field)
        self.assertFalse(field & self.rows.keys())

    def test_wrong_target_or_missing_exit_rejected(self):
        sites, exits, _ = chain.scope._sources()
        p = (3020, 4, 12)
        for tampered in ({p: [(4260, (3000, 112, 81))]}, {p: [*exits[p], *exits[p]]}):
            with self.assertRaises(ValueError):
                chain._plans(sites, exits | tampered)
        del exits[p]
        with self.assertRaises(ValueError):
            chain._plans(sites, exits)

    def test_reject_fabricated_exact_return_or_absent_role(self):
        table, plans = chain._plans(*chain.scope._sources()[:2])
        for k, v in (("exact", True), ("return_lists", [[0], [1], [2]])):
            data = chain._expected(table, plans)
            next(r for r in data if r["ref"] == 4261)[k] = v
            with patch.object(chain, "_measure", return_value=data), self.assertRaises(ValueError):
                chain.report("unused")


if __name__ == "__main__":
    unittest.main()
