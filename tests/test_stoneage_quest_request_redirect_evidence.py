"""Test archive joins rather than filling in replies from matching headers."""
from copy import deepcopy
from pathlib import Path
import unittest

from tools import stoneage_quest_request_redirect_evidence as audit


class RedirectEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.base = audit.controls.report()["entries"]
        cls.grouped = dict(REQUEST=audit.requests.report(), ACCEPT=audit.accepts.report(), MESSAGE=audit.messages.report())

    def test_complete_partition(self):
        rows, summary = self.doc["entries"], self.doc["summary"]
        self.assertEqual(summary["same_input"], dict(REQUEST=9, ACCEPT=5, MESSAGE=19))
        self.assertEqual(summary["different_only"], dict(REQUEST=6, ACCEPT=2, MESSAGE=37))
        self.assertEqual(sum(r["same_input"] is None for r in rows), 115)
        self.assertEqual([r["index"] for r in rows], [r["index"] for r in self.base])
        self.assertEqual(self.doc["sha256"], audit.digest(rows))
        for r in rows:
            self.assertEqual(r["same_input"] is None, r["target"] is None)
            self.assertEqual(r["evidence"] is None, r["target"] is None)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_distinct_types_of_comparable_input(self):
        self.assertTrue(audit.report(index=7)["evidence"]["control"])
        self.assertIsNone(audit.report(index=28)["evidence"]["control"])
        self.assertTrue(audit.report(index=22)["same_input"])
        self.assertFalse(audit.report(index=22)["evidence"]["same_input_replies"])
        self.assertFalse(audit.report(index=121)["same_input"])
        self.assertIsNone(audit.report(index=180)["same_input"])
        self.assertIsNone(audit.report(index=146)["header"])
        self.assertEqual(audit.report(index=146)["status"], "MESSAGE")

    def test_no_duplicate_or_missing_address(self):
        for kind in self.grouped:
            data = deepcopy(self.grouped)
            group = data[kind]["entries"]
            first = group.pop(0)
            with self.assertRaises(ValueError):
                audit._join(self.base, data)
            group.extend([first, first])
            with self.assertRaises(ValueError):
                audit._join(self.base, data)

    def test_reject_wrong_owner_and_substituted_evidence(self):
        for i, key, v in [(6, "selected_number", 1), (7, "inverted", True), (39, "early_change", None),
                          (121, "section", ""), (235, "before", []), (274, "trace", "")]:
            row = audit.report(index=i)
            with self.subTest(i=i), self.assertRaises(ValueError):
                audit._check(row, dict(row["evidence"], **{key:v}))

    def test_document_matches_report(self):
        doc = Path(audit.__file__).resolve().parents[1] / "docs/continuity/STONEAGE-QUEST-CONDITION-REDIRECTS-20261228.md"
        self.assertIn("\n".join(audit.table(self.doc["entries"])), doc.read_text(encoding="utf8"))
        for i in [1.0, True, 216, -1]:
            with self.assertRaises(ValueError):
                audit.report(index=i)


if __name__ == "__main__":
    unittest.main()
