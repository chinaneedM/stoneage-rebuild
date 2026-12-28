"""Separate additional take receipts from duplicate prefixes and failed grants."""
from copy import deepcopy
from dataclasses import replace
import unittest

from tools import stoneage_quest_request_additional_issues as audit


class AdditionalIssues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["number"]: r for r in cls.doc["entries"]}
        cls.blocks = {b["event_number"]: b for b in audit.frozen_catalogue()["source_event_blocks"]
                      if b["raw_type"] == "REQUEST" and b["event_number"] in cls.rows}
        modules = (*{m for m, _, _ in audit.SITES.values()}, audit.parallel, audit.supplied)
        cls.docs = {m: audit._load(m.NAME, m.BLOB) for m in modules}

    def test_scope_and_unique_addresses(self):
        self.assertEqual(self.doc["summary"], dict(
            groups=6, original_addresses=13, matched_numbers=[13, 17, 39, 40], remaining_numbers=[19, 65],
            matches=4, different=49, different_kinds=dict(carried=1, control=13, later_failure=16,
                                                        loaded=3, parallel=16),
            failed=11, failures=dict(factory=3, full=5, insert=3), same_input_failures=4))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertFalse(any(self.doc["limits"].values()))
        previous = audit.openings.report()
        seen = {(v["source"], tuple(v["position"])) for r in previous["entries"] for v in r["issues"]}
        for r in self.rows.values():
            for key in ("matches", "different", "failed"):
                for v in r[key]:
                    addr = v["source"], tuple(v["position"])
                    self.assertNotIn(addr, seen)
                    seen.add(addr)
                    m, = (m for m in self.docs if m.NAME == v["source"])
                    raw = audit._at(self.docs[m], v["position"])
                    self.assertEqual((m.BLOB, audit.digest(raw)), (v["blob"], v["trace"]))
                    self.assertEqual(raw["selected"][:2], [r["selected"]]*2)
                    self.assertEqual([0, *raw["headers"][0]], r["header"])
                    self.assertEqual(raw["replies"][0], 4)
                    self.assertEqual(v["same_input"], r["before"] == v["before"])
                    self.assertEqual(v["take_call"] is None, key == "failed")
                    self.assertEqual(r["number"] in raw["post"][1], key != "failed")
        self.assertEqual(len(seen), 136)

    def test_four_distinct_takes_with_equal_inputs(self):
        samples = [(13, 249, ["13", "request"], 2431), (17, 152, ["17", "request"], 2505),
                   (39, 179, ["route", 0], 2699), (40, 124, ["route", 0], None)]
        for n, pos, suffix, item in samples:
            r = self.rows[n]
            v, = r["matches"]
            self.assertEqual(r["position"], ["observations", pos])
            self.assertFalse(r["has_same_input"])  # original interval comparison
            self.assertEqual(v["position"], ["observations", *suffix])
            self.assertEqual(v["before"], r["before"])
            self.assertEqual(v["differences"], [])
            self.assertTrue(v["decline"])
            self.assertEqual(v["take_call"], [1, 2 if item else 0, n])
            self.assertEqual(v["post"], [[[5, item]] if item else [], [n], *v["before"][2:]])

    def test_failed_creation_insertion_and_full_bags(self):
        for n in (13, 39):
            failed = {v["outcome"]: v for v in self.rows[n]["failed"]}
            for key, actions in (("factory", [["create"]]), ("insert", [["create"], ["insert"]])):
                v = failed[key]
                self.assertEqual(v["before"], self.rows[n]["before"])
                self.assertEqual(v["post"], v["before"])
                self.assertEqual(v["changes"], [[1, actions]])
                self.assertFalse(v["inserted"])
            self.assertEqual(len(failed["full"]["before"][0]), 15)
            self.assertFalse(failed["full"]["changes"])
        # The no-item take for 40 still succeeds at capacity.
        full, = (v for v in self.rows[40]["different"] if v["position"][-1] == "request_full")
        self.assertEqual(full["changes"], [[1, [["take", 40]]]])

    def test_remaining_input_gaps(self):
        a, b = self.rows[19], self.rows[65]
        self.assertFalse(a["matches"] or b["matches"])
        self.assertEqual(a["before"], [[[5, 2466]], [], [], 1, 20])
        for v in a["issues"] + a["different"] + a["failed"]:
            self.assertEqual(v["before"][1:4], [[18], [], 15])
        self.assertEqual(b["before"], [[], [64], [], 1, 20])
        carried, = (v for v in b["different"] if v["kind"] == "carried")
        self.assertEqual(carried["previous"], ["observations", "64", "missing"])
        self.assertEqual(carried["differences"], ["end"])
        low, = (v for v in b["different"] if v["position"][-1] == "only_now64")
        self.assertEqual(low["differences"], ["level"])
        self.assertEqual(low["before"][3], 0)

    def test_identical_supplied_prefixes_are_separate_addresses(self):
        for n in (13, 39, 40):
            r = self.rows[n]
            later = [v for v in r["different"] if v["kind"] == "later_failure"]
            self.assertEqual(len(later), 2*len(r["issues"]))
            for v in later:
                self.assertIn(v["position"][2], ("factory", "insert"))
                self.assertEqual(v["outcome"], "take")
                self.assertIn(v["trace"], [s["trace"] for s in r["issues"]])
                self.assertEqual(v["differences"], ["slots"])

    def test_reject_wrong_owner_message_and_forged_take(self):
        r = self.rows[17]
        block = self.blocks[17]
        for patch in (dict(script=self.rows[39]["script"]), dict(group=True),
                      dict(section=self.rows[39]["section"]), dict(has_same_input=True)):
            with self.assertRaises(ValueError):
                audit._owner(dict(r, **patch), block)
        trial = next(audit._trials(17, self.docs))
        source = self.docs[audit.branches]["observations"]["17"]
        raw = source["request"]
        for case, sample in ((replace(trial, script=r["script"]+"a"), raw),
                             (trial, source["active"]), (trial, source["routes"]["171"][0]),
                             (trial, dict(raw, selected=[[True, 1], [1, 1]])),
                             (trial, dict(raw, changes=[[1, [["take", 17]]]])),
                             (trial, dict(raw, post=r["before"]))):
            with self.assertRaises(ValueError):
                audit._check(r, case, sample, [2505])

    def test_reject_foreign_prefix_and_reused_address(self):
        source = deepcopy(self.docs[audit.supplied])
        source["trials"]["supplied-39"]["factory"][0] = source["trials"]["supplied-40"]["factory"][0]
        with self.assertRaises(ValueError):
            list(audit._trials(39, {**self.docs, audit.supplied: source}))
        used = {(audit.collections.NAME, audit.serialize(["observations", "13", "request"]))}
        original, = (r for r in audit.openings.report()["entries"] if r["number"] == 13)
        with self.assertRaises(ValueError):
            audit._entry(original, self.blocks[13], self.docs, used)
        altered = audit.report()
        altered["entries"][0]["matches"].clear()
        self.assertEqual(audit.report(), self.doc)


if __name__ == "__main__":
    unittest.main()
