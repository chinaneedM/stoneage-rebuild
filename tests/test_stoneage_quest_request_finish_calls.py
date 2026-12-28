"""Check completion evidence by phase, physical address and returned flag delta."""
from collections import Counter
from copy import deepcopy
from functools import cache
import unittest

from tools import stoneage_quest_request_finish_calls as audit


class FinishCalls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]

    def at(self, index):
        return [r for r in self.rows if r["index"] == index]

    def test_distinct_denominators(self):
        self.assertEqual(self.doc["summary"], dict(
            positions=136, files=14, inputs=127, traces=90, encodings=dict(direct=67, matrix=69),
            opening_witnesses=97, intervals=dict(pair=30, multiple=18), shared_positions=9,
            finish_positions=57, finish_calls=59, flags=30, finish_numbers=29,
            phases={"2": 52, "3": 6, "4": 1}, active_removed=54, clear_inactive=3,
            finish_with_insert=45, finish_without_request=8, finish_missing_item=4, insert_without_finish=76))
        shared = [r for r in self.rows if r["opening_witness"] and r["interval"]]
        self.assertEqual(sorted(r["index"] for r in shared), [16, 26, 27, 28, 34, 48, 49, 56, 177])
        self.assertEqual(len({(r["source"], tuple(r["position"])) for r in self.rows}), 136)
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_only_direct_complete_returns_support_finish_calls(self):
        load = cache(audit._load)
        for r in self.rows:
            raw = audit.multiple._at(load(r["source"], r["blob"]), r["position"])
            if r["encoding"] == "matrix":
                self.assertEqual(raw[-1], r["trace"])
                self.assertEqual((r["finish_calls"], r["end_added"]), ([], []))
                continue
            self.assertEqual(audit.digest(raw), r["trace"])
            self.assertEqual(raw["stop"], "return")
            self.assertEqual(raw["post"], r["post"])
            self.assertTrue(set(r["before"][2]) <= set(raw["post"][2]))
            self.assertEqual(sorted(set(raw["post"][2]) - set(r["before"][2])), sorted(r["end_added"]))
            calls = [[p, j, op[1]] for p, ops in raw["changes"] for j, op in enumerate(ops) if op[0] == "finish"]
            self.assertEqual(calls, r["finish_calls"])
            self.assertEqual([c[2] for c in calls], r["end_added"])
            self.assertTrue(all(c[0] == len(raw["replies"]) for c in calls))
        self.assertEqual(self.at(0), [])
        warp = audit.effects.outcomes.materials.load_report()["observations"]["45"]["controls"]["without_flag"]
        self.assertIn(["finish", 45], warp["calls"])
        with self.assertRaises(ValueError):
            audit._pages([0, 1], warp)

    def test_joint_write_and_inherited_flag(self):
        for i, flags in ((55, [11]), (52, [10, 12]), (51, [9])):
            rows = self.at(i)
            self.assertEqual({r["interval"]["name"] for r in rows}, {"route-10", "route-11"})
            self.assertEqual(len({r["trace"] for r in rows}), 1)
            for r in rows:
                self.assertEqual(r["end_added"], flags)
                self.assertEqual(r["now_removed"], [r["number"]])
                self.assertEqual(12 in r["before"][2], i == 51)
        self.assertEqual([r["number"] for r in self.rows if 12 in r["end_added"]], [10, 10])
        self.assertFalse(self.at(53))
        self.assertFalse(self.at(54))

    def test_equivalent_delivery_at_different_sources_and_field_30_collision(self):
        a, b = self.at(13)
        self.assertEqual((a["before"], a["trace"], a["post"]), (b["before"], b["trace"], b["post"]))
        self.assertNotEqual(a["source"], b["source"])
        self.assertNotEqual(a["opening_witness"], b["opening_witness"])
        self.assertEqual(a["end_added"], [40])
        for index, fields in ((47, [1, 8]), (48, [2, 4])):
            rows = self.at(index)
            self.assertEqual(sorted(r["field30"] for r in rows), fields)
            self.assertEqual(len({r["trace"] for r in rows}), 1)
            self.assertEqual([r["field30"] for r in rows if r["opening_witness"]], [2] if index == 48 else [])
        changed = dict(self.at(48)[0], field30=4)
        with self.assertRaises(ValueError):
            audit._row(changed, audit.effects.outcomes.report()["entries"], audit._load, {})

    def test_clear_without_activity_and_full_bag(self):
        self.assertEqual(sorted(r["index"] for r in self.rows if r["clear_inactive"]), [17, 42, 61])
        a, b = self.at(17)
        self.assertEqual(a["post"], b["post"])
        self.assertNotEqual(a["before"], b["before"])
        self.assertCountEqual([a["now_removed"], b["now_removed"]], [[], [4]])
        for r in (a, b):
            self.assertEqual((r["end_added"], r["requested"], r["added"]), ([4], [2418], []))
        issued, = self.at(18)
        self.assertEqual((len(issued["added"]), issued["end_added"]), (15, []))
        alternate, = self.at(42)
        self.assertEqual((alternate["end_added"], alternate["requested"]), ([4], []))

    def test_failure_controls_are_separate_even_when_the_final_flags_are_identical(self):
        rows = self.at(177)
        self.assertCountEqual([r["control"] for r in rows], ["normal", "factory", "insert"])
        self.assertEqual(len({audit.serialize(r["before"]) for r in rows}), 1)
        for r in rows:
            self.assertEqual((r["end_added"], r["now_removed"], r["removed"]), ([28], [28], []))
            self.assertEqual(r["added"], [[10, 2517]] if r["control"] == "normal" else [])
            self.assertEqual(["insert"] in r["changes"][0][1], r["control"] != "factory")
            self.assertEqual(bool(r["interval"]), r["control"] == "normal")

    def test_phase_or_order_drift_is_rejected(self):
        r = self.at(52)[0]
        for mode in ("reverse", "duplicate", "skip", "early", "wrong_owner", "inherited", "missing"):
            changed = deepcopy(r)
            ops = changed["changes"][0][1]
            if mode == "reverse":
                ops[-2:] = reversed(ops[-2:])
            elif mode == "duplicate":
                ops.append(["finish", 12])
            elif mode == "skip":
                ops.pop()
            elif mode == "early":
                changed["changes"][0][0] = True
            elif mode == "wrong_owner":
                ops[-3] = ["clear", 12]
            elif mode == "inherited":
                changed["post"][2].remove(4)
            else:
                changed["post"][2].remove(12)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit._calls(r["number"], r["before"], changed, r["control"])
        phases = Counter(r["finish_phase"] for r in self.rows if r["end_added"])
        self.assertEqual(phases, {2: 50, 3: 6, 4: 1})
        late, = self.at(41)
        self.assertEqual(late["replies"], [4, 32, 32, 1])
        raw = audit.multiple._at(audit._load(late["source"], late["blob"]), late["position"])
        for patch in (dict(replies=[4, 32, 32, True]), dict(headers=raw["headers"][1:]),
                      dict(selected=raw["selected"][:-1])):
            with self.assertRaises(ValueError):
                audit._pages(raw["selected"][0], dict(raw, **patch))

    def test_bad_predecessor_cannot_be_borrowed_from_a_parallel_trial(self):
        intervals = audit._intervals([], audit.multiple.report()["entries"])
        (a, prev, *_), (b, other, *_) = [x for x in intervals if x[0]["number"] == 10]
        self.assertEqual(prev["trace"], other["trace"])
        self.assertNotEqual(a["position"], b["position"])
        with self.assertRaises(ValueError):
            audit._preceding(a, other, audit._load)

    def test_source_conflicts_are_rejected_before_any_deduplication(self):
        original = deepcopy(self.at(16)[0])
        interval = original.pop("interval")
        original.pop("opening_witness")
        table = {}
        audit._merge(table, original)
        with self.assertRaises(ValueError):
            audit._merge(table, original)
        for patch in (dict(trace="0"*64), dict(blob="0"*40), dict(field30=2), dict(ordinal=True),
                      dict(before=original["post"]), dict(end_added=[])):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._merge(table, dict(original, **patch), interval, True)
        audit._merge(table, original, interval, True)
        self.assertEqual(len(table), 1)
        with self.assertRaises(ValueError):
            audit._merge(table, original, interval, True)


if __name__ == "__main__":
    unittest.main()
