"""Clock comparison cases, separate from movement and active edges."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_clock as clock


class ClockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = clock.load_report()
        cls.summary = clock.verify(cls.report)
        cls.cases = clock._projection()

    def test_full_period_and_all_phase_boundaries(self):
        self.assertEqual(len(self.cases), 5400)
        for unit, output in ((0, 2), (200, 2), (201, 3), (300, 3), (301, 0),
                             (700, 0), (701, 1), (930, 1), (931, 2), (1023, 2)):
            self.assertEqual(clock.phase(unit), output)
        for bad in (-1, 1024, True, 1.0):
            with self.assertRaises(ValueError):
                clock.phase(bad)
        for row in self.cases:
            self.assertEqual(row[0], -1)
            self.assertEqual(sum(v != -1 for v in row), 1)
            self.assertTrue(all(v in (-1, i) for i, v in enumerate(row[1:])))

    def test_literal_order_empty_returns_and_case(self):
        results = self.report["observation"]["helper"]["decode"]
        self.assertEqual([v for v, _ in results[:5]], [2, 1, 1, 1, 0])
        self.assertEqual(results[5:12], [[-1, [0, 1, 2]]] * 7)
        self.assertEqual([v for v, _ in results[12:]], [1, 0, 0, 0])
        self.assertEqual(self.report["observation"]["helper"]["invalid_mode"], [-1, []])

    def test_duplicate_portals_do_not_triple_count_a_phase(self):
        coverage = self.summary["coverage"]
        self.assertEqual(coverage["41"], {"codes": [1, 2], "matching_seconds": 2763})
        self.assertEqual(coverage["42"], {"codes": [0], "matching_seconds": 2109})
        self.assertEqual(self.summary["unmatched_seconds"], 528)
        self.assertEqual(sum(v["matching_seconds"] for v in coverage.values()) + 528, clock.DAY)
        self.assertEqual(self.summary["comparison_cases"], 27000)
        self.assertFalse(any(self.report["limits"].values()))

    def test_numeric_drift_and_runtime_promotion_fail(self):
        for case in ("type", "token", "coverage", "digest", "gate", "edge"):
            changed = deepcopy(self.report)
            observation = changed["observation"]
            if case == "type":
                observation["helper"]["decode"][1][0] = True
            elif case == "token":
                observation["clock"]["token_literal_order"].reverse()
            elif case == "coverage":
                changed["summary"]["coverage"]["41"]["matching_seconds"] += 1213
            elif case == "digest":
                observation["helper"]["comparison_sha256"] = "f" * 64
            elif case == "gate":
                observation["clock"]["time_gate_activated"] = True
            else:
                changed["limits"]["new_edge"] = True
            with self.subTest(case=case), self.assertRaises(ValueError):
                clock.verify(changed)
