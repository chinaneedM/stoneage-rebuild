"""Retain every numbered first-window and issue address, including equal traces."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_issue_openings as audit


class IssueOpenings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.first = audit.conditions.load_report()
        cls.refs = audit.conditions.request_index()["requests"]
        cls.groups = audit.conditions._resolve(cls.refs, cls.first["supplements"])
        cls.parents = dict(interval=audit.intervals.report(), other=audit.other.report())

    def at(self, pos):
        row, = (r for r in self.rows if r["position"] == ["observations", pos])
        return row

    def original(self, pos):
        ref = self.at(pos)["issues"][0]
        issue = self.parents[ref["cohort"]]["entries"][ref["index"]]
        raw = audit._at(audit._load(ref["source"], ref["blob"]), ref["position"])
        return issue, raw

    def test_full_scope_and_absolute_opening_indices(self):
        summary = self.doc["summary"]
        self.assertEqual({k: summary[k] for k in ("groups", "sections", "numbers", "joint_openings",
                          "opening_traces", "issues", "issue_traces", "cohorts", "multiple_issues")},
                         dict(groups=62, sections=58, numbers=52, joint_openings=4, opening_traces=19,
                              issues=72, issue_traces=67, cohorts=dict(interval=48, other=24), multiple_issues=5))
        self.assertEqual([r["position"][1] for r in self.rows],
                         [0, 2, 5, 18, 20, 23, 26, 29, 34, 40, 43, 65, 71, 74, 98, 114, 124, 126,
                          132, 139, 141, 143, 145, 148, 152, 155, 157, 160, 164, 168, 179, 182, 187,
                          189, 193, 195, 197, 200, 203, 206, 208, 210, 213, 217, 220, 224, 226, 228,
                          231, 236, 240, 245, 249, 251, 253, 256, 259, 268, 272, 275, 285, 293])
        self.assertEqual(self.doc["sha256"], audit.digest([self.rows, self.doc["joint"]]))
        self.assertEqual([r["number"] for r in self.rows if not r["closed"]], [65])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_all_sources_and_input_fields(self):
        seen = set()
        for r in self.rows:
            self.assertEqual((r["source"], r["blob"]), (audit.conditions.NAME, audit.conditions.BLOB))
            raw = audit._at(self.first, r["position"])
            self.assertEqual(raw, [[r["ordinal"], r["group"]], "return", r["header"], r["number"] == 2, None])
            self.assertEqual(r["trace"], audit.digest(raw))
            self.assertTrue(r["issues"])
            for ref in r["issues"]:
                key = ref["cohort"], ref["index"]
                self.assertNotIn(key, seen)
                seen.add(key)
                issue = self.parents[key[0]]["entries"][key[1]]
                for k in ("script", "ordinal", "number", "section", "group"):
                    self.assertEqual(r[k], issue[k])
                for k in ("source", "blob", "position", "trace", "take_call", "before"):
                    self.assertEqual(issue[k], ref[k])
                self.assertNotEqual(r["source"], ref["source"])
                self.assertEqual([0, *issue["headers"][0]], r["header"])
                a, b = [*r["before"], r["field30"]], [*issue["before"], issue.get("field30")]
                self.assertEqual(ref["same_input"], a == b)
                self.assertEqual(ref["differences"], [name for name, x, y in zip(audit.FIELDS, a, b, strict=True)
                                                       if x != y])
            self.assertEqual(r["has_same_input"], any(v["same_input"] for v in r["issues"]))
        self.assertEqual(seen, {(k, j) for k, parent in self.parents.items() for j in range(len(parent["entries"]))})

    def test_equal_windows_and_joint_priority_are_distinct(self):
        joint = self.doc["joint"]
        self.assertEqual([r["position"][1] for r in joint], [46, 77, 216, 223])
        for control, pos in zip(joint, [40, 71, 210, 217], strict=True):
            first = self.at(pos)
            self.assertEqual(control["group"], 0)
            self.assertEqual((control["key"], control["selected"], control["trace"]),
                             (first["key"], first["selected"], first["trace"]))
            self.assertNotEqual([control["before"], control["field30"]], [first["before"], first["field30"]])
            self.assertFalse({"issues", "replies", "post", "take_call"} & control.keys())
        self.assertEqual([r["field30"] for r in self.rows if r["field30_read"]], [2, 4, 1, 8])
        self.assertEqual([r["field30"] for r in joint], [None, None, 6, 9])
        self.assertEqual(self.at(210)["trace"], self.at(217)["trace"])
        self.assertNotEqual(self.at(210)["script"], self.at(217)["script"])

    def test_distinct_addresses_and_slot_permutations(self):
        self.assertEqual({r["number"]: len(r["issues"]) for r in self.rows if len(r["issues"]) > 1},
                         {9: 2, 13: 6, 17: 3, 23: 2, 24: 2})
        for pos, traces in ((152, 1), (249, 6)):
            r = self.at(pos)
            self.assertFalse(r["has_same_input"])
            self.assertEqual(len({v["trace"] for v in r["issues"]}), traces)
            self.assertEqual(len({audit.digest(v["before"]) for v in r["issues"]}), traces)
            self.assertEqual(len({tuple(v["position"]) for v in r["issues"]}), len(r["issues"]))
            self.assertTrue(all(v["differences"] == ["slots"] for v in r["issues"]))

    def test_replacement_and_flag_conflict_remain_separate_from_first_window(self):
        for pos, diff in ((20, ["level"]), (23, ["slots", "level"]), (206, ["slots", "end"])):
            self.assertEqual(self.at(pos)["issues"][0]["differences"], diff)
        self.assertEqual(self.at(23)["before"][0], [[5, 2517]])
        self.assertEqual(self.at(23)["issues"][0]["before"][0][-1], [10, 2517])
        self.assertEqual(self.at(5)["before"], [[[5, 2687]], [37], [], 50, 20])
        self.assertTrue(self.at(5)["has_same_input"])
        issue, _ = self.original(5)
        self.assertEqual(issue["post"][1:3], [[37], [37]])
        self.assertNotIn("post", self.at(5))

    def test_reject_foreign_equal_header_joint_and_bad_take(self):
        first = self.at(217)
        issue, raw = self.original(217)
        for op, alt in ((self.at(210), issue), (self.doc["joint"][3], issue),
                        (first, dict(issue, field30=True)), (first, dict(issue, field30=8)),
                        (first, dict(issue, group=True)), (first, dict(issue, section=self.at(210)["section"])),
                        (first, dict(issue, take_call=[1, 0, 99])), (first, dict(issue, headers=[[32, 234]])),
                        (first, dict(issue, source=audit.conditions.NAME))):
            with self.subTest(pos=op["position"]), self.assertRaises(ValueError):
                audit._compare(op, self.groups[op["key"]], alt, raw)
        issue, raw = self.original(23)
        with self.assertRaises(ValueError):
            audit._compare(self.at(23), self.groups[self.at(23)["key"]], dict(issue, before=self.at(20)["before"]), raw)

    def test_reject_inversion_early_change_and_field_alias(self):
        for col, changed in ((0, [2, True]), (0, [2, 2]), (1, "_rand"), (2, [False, 12, 234]),
                             (3, 1), (4, [])):
            doc = deepcopy(self.first)
            doc["observations"][210][col] = changed
            with self.subTest(col=col), self.assertRaises(ValueError):
                list(audit._openings(self.refs, self.groups, doc))
        doc = deepcopy(self.first)
        doc["observations"][210] = doc["observations"][211]
        with self.assertRaises(ValueError):
            list(audit._openings(self.refs, self.groups, doc))

    def test_no_reordered_or_duplicate_issue_addresses(self):
        for repeat in (True, False):
            parents = deepcopy(self.parents)
            doc = parents["interval"]
            a, b = self.at(152)["issues"][:2]
            rows = doc["entries"]
            if repeat:
                rows[b["index"]] = rows[a["index"]]
                doc["sha256"] = audit.digest(rows)
            else:
                rows.reverse()
            openings = audit._openings(self.refs, self.groups, self.first)
            error = "duplicate issue address" if repeat else "changed issue list or ordering"
            with self.assertRaisesRegex(ValueError, error):
                audit._join(openings, self.groups, parents)
        changed = audit.report()
        changed["entries"][0]["issues"][0]["position"].clear()
        self.assertEqual(audit.report(), self.doc)


if __name__ == "__main__":
    unittest.main()
