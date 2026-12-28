"""Never collapse condition groups to one section-wide success bit."""
from copy import deepcopy
from pathlib import Path
import unittest

from tools import stoneage_quest_request_minus_exchange_groups as audit


class ExchangeGroups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.base = audit.positions.report()["entries"]
        cls.archives = dict(site=audit.sites.report()["entries"], remaining=audit.remaining.report()["entries"],
                            handoff=audit.handoff.report()["entries"])
        cls.changes = audit.changed.report()["entries"]

    def test_disjoint_partition_and_comparison_fields(self):
        rows = self.doc["entries"]
        self.assertEqual([r["index"] for r in rows], [r["index"] for r in self.base if r["category"] == "prior_exchange"])
        self.assertEqual(self.doc["summary"], dict(
            groups=60, sections=46, scripts=26, cohorts=dict(site=31, remaining=24, handoff=5),
            formats=dict(batch=31, compact=24, full_baseline=2, order_variant=3),
            results=dict(complete=53, partial=3, no_call=4), different_balance=[0,4,6,8],
            partial=[348,358,368], no_call=[208,210,211,212], removed=93, requested=79, added=76, reselections=43))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertTrue(all(set(("field17","now","end")) <= set(r["comparison"]["unknown"]) for r in rows))

    def test_outer_success_does_not_imply_complete_grant(self):
        for i in (348,358,368):
            r = audit.report(index=i)
            v = r["comparison"]
            self.assertEqual(len(r["before"][0]), 14)
            self.assertEqual((v["outer"], v["grant"], len(v["requested"]), len(v["added"])), (1,0,2,1))
            self.assertEqual(v["format"], "batch")
            self.assertIn("projection_trace", v)
        for i in (208,210,211,212):
            self.assertIsNone(audit.report(index=i)["comparison"]["outer"])

    def test_hand_off_compact_and_complete_windows_kept_separate(self):
        for i in (70,71,213):
            self.assertEqual(audit.report(index=i)["comparison"]["format"], "order_variant")
        for i in (161,345):
            self.assertEqual(audit.report(index=i)["comparison"]["format"], "full_baseline")
        self.assertEqual(audit.report(index=70)["comparison"]["added"], [[8,2506]])
        self.assertFalse(audit.report(index=70)["comparison"]["removed"])

    def test_changed_confirmations_not_in_ordinary_comparisons(self):
        r = audit.report(index=343)
        w, = r["reselections"]
        self.assertEqual(w["comparable_opening"]["index"], 341)
        self.assertEqual(len(w["added"]), 4)
        self.assertNotEqual(w["position"],r["comparison"]["position"])
        with self.assertRaises(ValueError):
            audit._join(self.base, self.archives, self.changes + self.changes[:1])

    def test_reject_shared_batch_without_bag_index_and_partial_projection(self):
        op = deepcopy(self.archives["site"][0])
        del op["baseline"]["bag_index"]
        with self.assertRaises(ValueError):
            audit._compare(op, "site")
        op = deepcopy(next(r for r in self.archives["site"] if r["index"] == 348))
        row = audit._selected(op, "site")
        row["result"] = "complete"
        with self.assertRaises(ValueError):
            audit._compare(op, "site")
        with self.assertRaises(ValueError):
            audit._join(self.base, dict(self.archives, handoff=[]), self.changes)

    def test_generated_table_and_strict_scan_lookup(self):
        doc = Path(audit.__file__).resolve().parents[1] / "docs/continuity/STONEAGE-QUEST-MINUS-EXCHANGES-20261228.md"
        self.assertIn("\n".join(audit.table(self.doc["entries"])), doc.read_text(encoding="utf8"))
        for i in (False,True,0.0,"70",350,417):
            with self.assertRaises(ValueError):
                audit.report(index=i)
        audit.report(index=0)["comparison"].clear()
        self.assertEqual(audit.report(index=0)["comparison"]["differences"], ["gold"])


if __name__ == "__main__":
    unittest.main()
