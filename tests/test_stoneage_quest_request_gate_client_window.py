from collections import Counter
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_client_window as gate


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = gate.report()
        cls.rows = {r["ref"]: r for r in cls.doc["rows"]}

    def test_all_timed_sources(self):
        self.assertEqual(len(self.rows), 14)
        self.assertEqual(Counter(r["marker"] for r in self.rows.values()), {"M": 7, "A": 5, "N": 2})
        self.assertEqual(len({tuple(r["source"]) for r in self.rows.values()}), 14)
        self.assertEqual({r["source"][0] for r in self.rows.values()}, {400, 500, 1000, 2000, 3000, 4000})
        self.assertEqual(self.doc["units_per_site"], 1024)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_a_window_is_larger_only_between_units_201_and_300(self):
        for ref in (2786, 4074, 4196, 4270, 4309):
            r = self.rows[ref]
            self.assertEqual((r["code"], r["accepted_units"]), (7, [[0, 300], [931, 1023]]))
            self.assertEqual((r["seconds"], r["helper_seconds"], r["client_only"]), (2078, 1550, 528))
            self.assertEqual(r["sampled"], [1, 1, 1, 1, 0, 0, 0, 0, 1, 1])

    def test_other_two_categories_agree(self):
        for r in self.rows.values():
            self.assertEqual(r["helper_only"], 0)
            if r["marker"] == "M":
                self.assertEqual([r["accepted_units"], r["seconds"], r["client_only"]], [[[701, 930]], 1213, 0])
            if r["marker"] == "N":
                self.assertEqual([r["accepted_units"], r["seconds"], r["client_only"]], [[[301, 700]], 2109, 0])
        for unit in range(1024):
            self.assertEqual(sum(gate._model(code, unit) for code in (6, 7, 8)), 1)

    def test_ordinary_and_unrelated_events(self):
        self.assertEqual(self.doc["control_count"], 550)
        for unit in (0, 201, 301, 701, 931):
            self.assertEqual([gate._model(code, unit) for code in (0, 1, 2, 3, 4, 5, 9, 4095)],
                             [0, 0, 0, 1, 0, 0, 0, 0])

    def test_changed_window_fails_binding(self):
        with patch.dict(gate.ALLOWED, {7: (0,)}), self.assertRaises(ValueError):
            gate.report()

    def test_missing_timed_entrance_rejected(self):
        with patch.object(gate, "_sites", return_value=gate._sites()[:-1]), self.assertRaises(ValueError):
            gate.report()


if __name__ == "__main__":
    unittest.main()
