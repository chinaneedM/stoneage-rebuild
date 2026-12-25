from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_income as income


class IncomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.floors = income.floor_sets()
        cls.small, cls.large = (income.income_report(cls.floors[n]) for n in (88, 155))

    def test_both_starts_and_directed_paid_edge_controls(self):
        plain, timed = income.access._classic()
        active = plain + income.access._extension()
        arcs = [(e.source[0], e.destination[0]) for e in active]
        candidates = income.access._references(timed)
        five = [(e.source[0], e.destination[0]) for e in candidates if type(e.ref) is int]
        paid = [e for e in candidates if e.condition == "fee_300"]
        self.assertEqual((len(arcs), len(timed), len(five), len(paid)), (2814, 14, 5, 3))
        for start in (31003, 31103):
            base = income._reach(arcs, start)
            self.assertEqual(self.floors[88] - base, {41, 42})
            self.assertEqual(income._reach(arcs + five, start), self.floors[88])
            self.assertTrue(self.floors[88] < self.floors[155])
            self.assertFalse({200, 20401} & self.floors[155])
            for edge in paid:
                source, target = edge.source[0], edge.destination[0]
                further = income._reach(arcs + five + [(source, target)], start)
                self.assertEqual(20401 in further, target in (31401, 31501))

    def test_scope_counts_and_identity(self):
        for report, count, scripts, sections, grants, writers in (
                (self.small, 88, 50, 219, 3, 0), (self.large, 155, 72, 327, 39, 6)):
            self.assertEqual(report["summary"], dict(floors=count, scripts=scripts, sections=sections, getstone=1,
                             producers_2708=writers, vessel_grant_sections=grants, fixture_gold=99,
                             fee=300, shortfall=201))
            self.assertEqual(report["floors_sha256"], income.digest(sorted(self.floors[count])))
            self.assertEqual(report, json.loads(json.dumps(report)))
            self.assertFalse(any(report["limits"].values()))
        altered = self.floors[88] - {41} | {20401}
        for bad in (altered, self.floors[88] - {42}, list(self.floors[155]),
                    self.floors[88] - {40} | {40.0}, self.floors[88] - {40} | {True}):
            with self.assertRaises(ValueError):
                income.income_report(bad)

    def test_credit_does_not_supply_the_missing_balance(self):
        inputs, credit = self.small["inputs"], self.small["credit"]
        self.assertEqual((inputs["level"], inputs["after_origin"]), (31, [2414]))
        self.assertEqual(inputs["supplied_pairs"], [[300, 0], [301, 1]])
        self.assertFalse(inputs["journey_funds_earned"])
        self.assertEqual(inputs["quest_window_writes"], 0)
        self.assertEqual((credit["point"], credit["ordinal"]), ([300, 407, 298], 0))
        self.assertEqual(credit, self.large["credit"])
        row = credit["control"]
        self.assertEqual((row["level"], row["preloaded"], row["trials"]), (1, 2708, 10))
        self.assertEqual(row["extra_one_of"], list(range(2709, 2719)))
        self.assertEqual((row["before"], row["after"], row["delta"]), (99, 1248, 1149))
        self.assertEqual((row["empty_writes"], row["single_trials"], row["single_item_writes"]), (0, 3, 0))

    def test_expanded_candidates_still_contain_vessel_references(self):
        rows = self.large["producers_2708"]
        self.assertEqual([(r["floors"], r["ordinal"]) for r in rows],
                         [([30008], 3)] * 3 + [([30011], 3), ([30012], 9), ([30001], 9)])
        self.assertFalse(any(r["in_scope"] for r in self.small["producers_2708"]))
        self.assertTrue(all(r["in_scope"] for r in rows))
        for row in rows:
            for key in ("predicate_refs", "debit_refs"):
                self.assertTrue(set(row[key]))
                self.assertTrue(set(row[key]) <= set(range(2710, 2719)))
        # Different predicate and debit lists are retained independently.
        self.assertNotEqual(rows[0]["predicate_refs"], rows[0]["debit_refs"])

    def test_new_issuance_or_credit_requires_review(self):
        _, _, (owners, blocks) = income._shared()
        candidate = next(b for b in blocks if b["script_path"] == income.remaining.SINK
                         and b["script_block_ordinal"] == 1)
        for key in ("credit", "source", "random"):
            changed = deepcopy(candidate)
            if key == "credit":
                changed["source_operations"]["GetStone"] = 1
            elif key == "source":
                changed["item_numeric_refs"]["predicate_ITEM"] = []
            else:
                changed["item_numeric_refs"]["GetRandItem"] = [2708]
            with self.assertRaises(ValueError):
                income._scan(self.floors[88], owners, blocks + [changed])

    def test_preloaded_control_cannot_be_assigned_level_31(self):
        original = income.remaining.vectors
        from dataclasses import replace

        def substitute(path):
            for case in original(path):
                yield replace(case, level=31) if case.tag == "excluded-2709" else case

        with patch.object(income.remaining, "vectors", substitute), self.assertRaises(ValueError):
            income._positive_control()

    def test_report_copies_do_not_modify_shared_evidence(self):
        copy = income.income_report(frozenset(self.floors[88]))
        copy["credit"]["control"]["level"] = 31
        copy["producers_2708"][0]["debit_refs"].clear()
        self.assertEqual(income.income_report(self.floors[88]), self.small)


if __name__ == "__main__":
    unittest.main()
