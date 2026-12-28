"""Check first windows, actor comparisons and the limits of compact controls."""
from copy import deepcopy
from functools import cache
import unittest

from tools import stoneage_quest_request_level_slot_issues as audit


class LevelSlotIssues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["position"][1]: r for r in cls.doc["entries"]}
        cls.load = staticmethod(cache(audit._load))

    def test_scope_and_address_identity(self):
        self.assertEqual(self.doc["summary"], dict(
            groups=4, opening_traces=3, redirects=5, same_input_redirects=4, replies=18,
            indexed=4, same_input_replies=0, same_header_replies=15,
            outcomes=dict(taken=8, refusal=3, factory=3, insert=3, full=1),
            compact_controls=4, same_input_compact=0))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        for op in self.rows.values():
            original, = op["issues"]
            indexed, = [r for r in op["replies"] if r["indexed"]]
            for k in ("source", "blob", "position", "trace", "take_call", "before", "differences"):
                self.assertEqual(original[k], indexed[k])
            for r in op["replies"]:
                doc = self.load(r["source"], r["blob"])
                raw = audit.openings._at(doc, r["position"])
                self.assertEqual(audit.digest(raw), r["trace"])
                self.assertEqual(raw["selected"][0], op["selected"])
                if r["previous"]:
                    self.assertEqual(audit.openings._at(doc, r["previous"])["post"], r["before"])
                self.assertEqual(r["same_input"], op["before"] == r["before"])
                self.assertEqual(r["same_header"], op["header"] == [0, *raw["headers"][0]])
        with self.assertRaises(ValueError):
            audit._summary([self.rows[20], self.rows[20]])

    def test_equal_opening_digests_with_different_owners_and_redirects(self):
        a, b = self.rows[20], self.rows[272]
        self.assertEqual(a["trace"], b["trace"])
        self.assertNotEqual(a["script"], b["script"])
        self.assertNotEqual(a["before"], b["before"])
        for index, alternate in ((20, 25), (23, 22), (268, 283), (272, 270)):
            op = self.rows[index]
            match, = [r for r in op["redirects"] if r["same_input"]]
            self.assertEqual(match["position"], ["observations", alternate])
            self.assertEqual((match["trace"], match["before"]), (op["trace"], op["before"]))
            self.assertNotEqual(match["from_key"], op["key"])
            self.assertFalse({"post", "take_call", "replies"} & match.keys())
        extra, = [r for r in b["redirects"] if not r["same_input"]]
        self.assertEqual((extra["position"][1], extra["differences"], extra["before"][2]), (281, ["end"], [4, 32, 34]))

    def test_station_items_and_active_refusal(self):
        empty, held = self.rows[20], self.rows[23]
        self.assertEqual(empty["before"], [[], [], [28], 1, 20])
        self.assertEqual(held["before"], [[[5, 2517]], [], [28], 1, 20])
        self.assertEqual({r["before"][3] for r in empty["replies"] + held["replies"]}, {31})
        self.assertEqual(held["issues"][0]["before"][0][-1], [10, 2517])
        refused, = [r for r in held["replies"] if r["outcome"] == "refusal"]
        self.assertEqual((refused["differences"], refused["replies"]), (["now", "level"], [8, 1]))
        self.assertFalse(refused["same_header"])
        self.assertEqual(refused["post"], refused["before"])
        states = sorted(empty["compact_controls"] + held["compact_controls"], key=lambda r: r["position"])
        self.assertEqual([s["position"] for s in states], [["checks", i, 3] for i in range(3, 7)])
        self.assertEqual([s["inserted"] for s in states], [[], [10], [10], []])
        self.assertTrue(all("replies" not in s and "take_call" not in s for s in states))

    def test_relay_failure_controls_and_earlier_returns(self):
        for pos, ids in ((268, [2606, 2605]), (272, [2606])):
            op = self.rows[pos]
            self.assertFalse(op["before"][0])
            controls = {r["outcome"]: r for r in op["replies"] if r["outcome"] != "taken"}
            for k in ("factory", "insert"):
                r = controls[k]
                self.assertEqual([item for _, item in r["before"][0]], ids)
                self.assertEqual((r["requested"], r["inserted"], r["take_call"]), ([2603], [], None))
                self.assertEqual(["insert"] in r["changes"][0][1], k == "insert")
            self.assertEqual(controls["refusal"]["differences"], ["slots", "now"])
            later = [r for r in op["replies"] if r["source"] == audit.sequence.NAME]
            self.assertEqual([r["differences"] for r in later], [["slots", "level"], ["slots", "end", "level", "field17"]])

    def test_reject_changed_pages_invented_take_or_missing_slot(self):
        op = self.rows[272]
        r, = [r for r in op["replies"] if r["outcome"] == "insert"]
        raw = audit.openings._at(self.load(r["source"], r["blob"]), r["position"])
        for patch in (dict(selected=[[True, 1], None, [1, 1]]), dict(replies=[32, 8]),
                      dict(changes=[[2, [["create"], ["insert"], ["take", 33]]]]),
                      dict(inserted=[6]), dict(post=op["before"]), dict(decline=True)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._reply(op, r["before"], dict(raw, **patch), dict(fault="insert"))
        doc = deepcopy(self.load(audit.revisits.NAME, audit.revisits.BLOB))
        doc["checks"][3][2][2][0] = [[5, 2517]]
        with self.assertRaises(ValueError):
            audit._compact({(r["script"], r["ordinal"]): r for r in self.rows.values()}, doc)
