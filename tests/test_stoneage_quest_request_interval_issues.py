"""Check addresses, overlapping prefixes and item histories on independent trials."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_interval_issues as audit


class IntervalIssues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.ends = audit.finish.report()["entries"]

    def test_scope(self):
        self.assertEqual(self.doc["summary"], dict(
            intervals=48, numbers=29, sections=34, condition_groups=38, traces=43,
            distance={"1": 26, "2": 15, "3": 2, "4": 2, "6": 3},
            issue_removals=1, issue_insertions=31, with_removals=37, with_preloaded_removals=12,
            removed=dict(initial=31, earlier=1, issue=22, intermediate=15),
            retained=dict(intermediate=21), other=dict(initial=2, earlier=7, issue=4, intermediate=9)))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([r["finish_position"] for r in self.rows],
                         [i for i, t in enumerate(self.ends) if t["interval"]])

    def test_distinct_contacts(self):
        self.assertEqual(self.doc["contact_summary"], dict(
            references=164, distinct=116, indexed=52, roles=dict(REQUEST=52, ACCEPT=64), removed=74, inserted=108))
        c = self.doc["contacts"]
        self.assertEqual(self.doc["contacts_sha256"], audit.digest(c))
        self.assertEqual([s["index"] for s in c if s["index"] is not None and not self.ends[s["index"]]["interval"]],
                         [16, 46, 49, 54])
        self.assertEqual(len([s for s in c if s["number"] == -1 and s["role"] == "REQUEST"]), 4)

    def test_earlier_issue_and_reused_slot(self):
        a, = audit.report(number=19)["entries"]
        self.assertEqual(a["start"], 1)
        self.assertEqual([(v["slot"], v["item"], v["step"], v["origin"]) for v in a["delivery_removed"]],
                         [(7, 2464, 2, "intermediate"), (5, 2466, 0, "earlier"), (6, 2463, 1, "issue")])
        self.assertEqual([v["number"] for v in a["steps"]], [18, 19, -1, 19])
        b, = audit.report(number=18)["entries"]
        self.assertEqual(b["delivery_retained"], [dict(slot=5, item=2465, step=3, origin="intermediate")])
        self.assertEqual(b["steps"][3]["added"], [[5, 2465]])
        self.assertEqual(a["steps"][3]["trace"], b["steps"][3]["trace"])
        self.assertNotEqual(a["steps"][3]["removed"], b["steps"][3]["removed"])

    def test_preloaded_and_untouched_items(self):
        doc = audit.report(number=17)
        self.assertEqual(doc["summary"]["removed"], {"initial": 9, "issue": 3})
        self.assertEqual(doc["summary"]["traces"], 1)
        self.assertEqual(len({tuple(r["position"]) for r in doc["entries"]}), 3)
        for n in (7, 8):
            row, = audit.report(number=n)["entries"]
            self.assertEqual(row["delivery_other"], [dict(slot=5, item=2414, step=None, origin="initial")])
        for n, count in ((4, 15), (28, 5)):
            result = audit.report(number=n)["summary"]
            self.assertEqual((result["removed"], result["retained"]), ({}, {"intermediate": count}))

    def test_anonymous_replacements_and_original_debit(self):
        for n, token, replacement in ((25, 2499, 2502), (26, 2500, 2501)):
            for r in audit.report(number=n)["entries"]:
                self.assertEqual(r["steps"][3]["number"], -1)
                self.assertEqual(r["steps"][3]["removed"], [dict(slot=6, item=token, step=2, origin="issue")])
                self.assertEqual(r["delivery_removed"], [dict(slot=6, item=replacement, step=3, origin="intermediate")])
        r, = audit.report(number=20)["entries"]
        self.assertEqual((r["cleared"], r["take_call"]), ([5], [1, 1, 20]))
        self.assertEqual(r["steps"][1]["removed"], [dict(slot=5, item=2486, step=0, origin="earlier")])

    def test_bad_binding_missing_inventory_and_retroactive_changes(self):
        a, = audit.report(number=19)["entries"]
        b, = audit.report(number=18)["entries"]
        binding = [a[k] for k in ("script", "ordinal", "position", "trace", "field30")]
        audit._match(a, binding)
        for i, wrong in enumerate((b["script"], True, b["position"], b["trace"], 0)):
            with self.subTest(i=i), self.assertRaises(ValueError):
                audit._match(a, [*binding[:i], wrong, *binding[i+1:]])
        for mode in ("prior", "item", "number", "actor"):
            wrong = deepcopy(b)
            if mode == "prior":
                wrong["steps"][0]["position"][-1] = 100
            elif mode == "item":
                wrong["steps"][3]["removed"][0]["step"] = 1
            elif mode == "number":
                wrong["steps"][3]["number"] = 18
            else:
                wrong["initial"][3] += 1
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit._contacts([a, wrong], self.ends)
        with self.assertRaises(ValueError):
            audit._summary([a, a])

    def test_unbound_or_untyped_numbers_fail(self):
        for n in (True, 1.0, "7", -1, 0, 38, 173):
            with self.subTest(number=n), self.assertRaises(ValueError):
                audit.report(number=n)

    def test_published_material_table(self):
        from pathlib import Path
        folder = Path(audit.__file__).resolve().parents[1] / "docs" / "continuity"
        report = folder / "STONEAGE-QUEST-ISSUE-SOURCES-20261228.md"
        lines = report.read_text(encoding="utf-8").splitlines()
        published = [line for line in lines if line.startswith("|")]
        self.assertEqual(len(published), 31)
        self.assertEqual(published, list(audit.table(self.rows)))
