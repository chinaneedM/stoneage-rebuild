"""The 14 outstanding groups are partitioned once, independently of trial counts."""
from copy import deepcopy
from pathlib import Path
import unittest

from tools import stoneage_quest_request_issue_comparisons as audit


class IssueComparisons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.primary = audit.openings.report()["entries"]

    def test_counts_and_keys(self):
        self.assertEqual(self.doc["summary"], dict(
            numbers=52, groups=62, statuses=dict(primary=48, independent=4, different_only=10),
            primary=72, primary_equal=51, extra=88,
            outcomes=dict(taken=59, factory=8, insert=8, full=8, abandon=2, refusal=3),
            extra_equal_takes=4, extra_equal_failures=4,
            unmatched=[20, 23, 40, 43, 71, 74, 126, 206, 268, 272]))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertFalse(any(self.doc["limits"].values()))
        addresses = [audit._address(r) for e in self.rows for r in e["issues"] + e["additional"]]
        self.assertEqual(len(set(addresses)), 160)
        for prior, row in zip(self.primary, self.rows, strict=True):
            self.assertTrue(all(row[k] == v for k, v in prior.items()))

    def test_equal_failures_not_promoted(self):
        self.assertEqual(sorted(r["number"] for r in self.rows if r["status"] == "independent"),
                         [13, 17, 39, 40])
        for n in (13, 39):
            r, = audit.report(number=n)["entries"]
            self.assertFalse(r["has_same_input"])
            equal = [v for v in r["additional"] if v["same_input"]]
            self.assertEqual(sorted(v["outcome"] for v in equal), ["factory", "insert", "taken"])
            self.assertEqual(sum(v["take_call"] is not None for v in equal), 1)
            self.assertTrue(all(v["before"] == r["before"] for v in equal))
        for n in (19, 25, 26, 31, 33, 34, 65):
            self.assertTrue(all(r["status"] == "different_only" for r in audit.report(number=n)["entries"]))

    def test_self_references_substitution_and_omission(self):
        parts = dict(other=audit.extra.report(), level_slot=audit.levels.report(), garuna=audit.garuna_aux.report())
        for mode in ("missing", "group", "position", "reused", "equal", "take", "failed", "repeated"):
            data = deepcopy(parts)
            row = next(r for r in data["other"]["entries"] if r["number"] == 13)
            child, = row["matches"]
            if mode == "missing":
                data.pop("garuna")
            elif mode == "group":
                row["group"] = True
            elif mode == "position":
                row["position"] = self.primary[0]["position"]
            elif mode == "reused":
                child.update({k: row["issues"][0][k] for k in ("source", "position")})
            elif mode == "equal":
                child["same_input"] = False
            elif mode == "take":
                child["changes"] = []
            elif mode == "failed":
                row["failed"][0]["outcome"] = "take"
            else:
                child["before"][1].append(13)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit._merge(self.primary, data)

    def test_exact_number_only(self):
        for n in (True, "13", 13.0, 0, -1, 999):
            with self.subTest(number=n), self.assertRaises(ValueError):
                audit.report(number=n)

    def test_published_table(self):
        path = Path(audit.__file__).resolve().parents[1] / "docs/continuity/STONEAGE-QUEST-ISSUE-COMPARISONS-20261228.md"
        lines = [s for s in path.read_text(encoding="utf-8").splitlines() if s.startswith("|")]
        self.assertEqual(len(lines), 16)
        self.assertEqual(lines, list(audit.table(self.rows)))
