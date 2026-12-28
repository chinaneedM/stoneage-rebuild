"""Disjoint comparison cohorts and exact archival lookup."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest

from tools import stoneage_quest_request_minus_evidence as audit


class MinusEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.base = audit.positions.report()
        redirect = audit.redirects.report()
        cls.parts = dict(keyword_competing=audit.keywords.report()["entries"],
                         service_decisions=audit.services.report()["entries"],
                         redirected=redirect["entries"], control=redirect["controls"])

    def test_distinguish_partial_clears_from_returned_debits(self):
        rows = self.doc["entries"]
        self.assertEqual([r["index"] for r in rows], list(range(417)))
        self.assertEqual(Counter(r["evidence_status"] for r in rows),
                         {"opening_only":310, "service_stop":77, "returned_debit":30})
        for row in rows:
            if row["evidence_status"] == "opening_only":
                self.assertIsNone(row["observed_removed"])
            elif row["evidence_status"] == "returned_debit":
                self.assertIn("post", row["trial"])
                self.assertNotIn("partial_snapshot", row["trial"])
            elif row["category"] == "keyword_competing":
                self.assertNotIn("post", row["trial"])
                self.assertIn("partial_snapshot", row["trial"])
            else:
                self.assertFalse(row["post_observed"])
                self.assertFalse(row["service_return_observed"])
        self.assertEqual(sum(bool(r["observed_removed"]) for r in rows), 98)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_lookup_does_not_conflate_scans_and_inputs(self):
        self.assertEqual([r["index"] for r in audit.report(input_index=85)], [85,86])
        self.assertEqual([r["index"] for r in audit.report(input_index=220)], [224,225])
        self.assertEqual(audit.report(index=415)["input_index"], 409)
        self.assertEqual(audit.report(input_index=410)[0]["index"], 416)
        for value in [True, -1, 417, "85", 85.0]:
            with self.assertRaises(ValueError):
                audit.report(index=value)
            with self.assertRaises(ValueError):
                audit.report(input_index=value)
        with self.assertRaises(ValueError):
            audit.report(index=1, input_index=1)

    def test_reject_removed_and_substituted_archive_rows(self):
        for key in self.parts:
            part = deepcopy(self.parts)
            part[key].pop()
            with self.assertRaises(ValueError):
                audit._bound(self.base, part)
        part = deepcopy(self.parts)
        part["service_decisions"][0]["post_observed"] = True
        with self.assertRaises(ValueError):
            audit._bound(self.base, part)
        part = deepcopy(self.parts)
        first = part["keyword_competing"][0]["trial"]
        first["returned"] = not first["returned"]
        with self.assertRaises(ValueError):
            audit._bound(self.base, part)

    def test_duplicate_address_cannot_supply_two_outcomes(self):
        part = deepcopy(self.parts)
        a,b = part["service_decisions"][:2]
        b["decision"] = a["decision"]
        with self.assertRaises(ValueError):
            audit._bound(self.base, part)

    def test_documented_partition_and_immutable_copy(self):
        doc = Path(audit.__file__).resolve().parents[1] / "docs/continuity/STONEAGE-QUEST-MINUS-INPUTS-20261228.md"
        self.assertIn("\n".join(audit.table(self.doc["entries"])), doc.read_text(encoding="utf8"))
        audit.report(index=225)["numbered"].clear()
        self.assertEqual(audit.report(index=225)["numbered"]["number"], 46)


if __name__ == "__main__":
    unittest.main()
