"""Keep distinct archive addresses, input differences and stopping points separate."""
from copy import deepcopy
from functools import cache
import unittest

from tools import stoneage_quest_request_unselected_controls as audit


class UnselectedControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.load = staticmethod(cache(audit._load))

    def test_preserve_every_contrast_and_recheck_source_positions(self):
        parent = audit.controls.report()
        self.assertEqual(self.doc["sources"]["inversions"], parent["sha256"])
        self.assertEqual(list(self.rows), [r["index"] for r in parent["entries"] if r["target"] is None])
        self.assertEqual(self.doc["summary"], dict(
            trials=115, inputs=103, statuses=dict(random_stop=114, empty_return=1),
            matched_trials=47, matched_inputs=41, unmatched_trials=68, matched_addresses=46,
            kinds=dict(compact=32, flag_scan=10, matrix=2, reopened=2),
            match_links=57, different_roster=3, different_field30=6, same_receipt=1))
        self.assertFalse(any(self.doc["limits"].values()))
        for r in self.doc["entries"]:
            for key in ("matches", "different_roster", "different_field30", "same_receipt"):
                for w in r[key]:
                    self.assertEqual(self.doc["sources"]["receipts"][w["source"]], w["blob"])
                    raw = audit._at(self.load(w["source"], w["blob"]), w["position"])
                    self.assertEqual(w["trace"], audit.digest(raw))
                    self.assertEqual(audit._category(r, w), key)
                    if key == "matches":
                        self.assertNotEqual(w["source"], r["source"])
                        self.assertEqual(w["stop"], "return" if r["index"] == 180 else "_rand")
                        self.assertNotIn("post", w)
        self.assertEqual(audit.digest(self.doc["entries"]), self.doc["sha256"])
        self.assertEqual(self.doc["sha256"], "963e5f1c5eefda0cef73a3651cab07c683e81de177ddbd9c185843b0f65202c6")

    def test_empty_return_is_not_a_random_stop(self):
        r = self.rows[180]
        self.assertEqual(r["before"], [[], [], [4], 0, 20])
        w, = r["matches"]
        self.assertEqual(w["source"], audit.ruri.NAME)
        self.assertEqual(w["position"], ["observations", "controls", "level_0"])
        raw = audit._at(self.load(w["source"], w["blob"]), w["position"])
        self.assertEqual([raw["stop"], raw["post"], raw["selected"]], ["return", r["before"], [[-1,-1]]])
        self.assertEqual([raw[k] for k in ("headers", "changes", "replies", "requested", "inserted", "cleared")],
                         [[] for _ in range(6)])

    def test_independent_reads_with_identical_traces(self):
        for i, j, positions in [(42,45,[1,4,10]), (73,76,[16,22])]:
            matches = self.rows[i]["matches"]
            self.assertEqual(matches, self.rows[j]["matches"])
            self.assertEqual([w["position"][-1] for w in matches], positions)
            self.assertEqual(len({w["trace"] for w in matches}), 1)
            self.assertEqual(len({w["control_ordinal"] for w in matches}), len(positions))
        self.assertEqual([w["position"] for w in self.rows[154]["matches"]],
                         [["observations", "17", "controls", "held"], ["observations", 48]])
        self.assertEqual(self.rows[207]["matches"][0]["position"], ["observations", 105])
        for i, pos, pet in [(199,84,[720,29]), (202,90,[719,29]), (205,96,[721,32])]:
            w, = self.rows[i]["matches"]
            other, = self.rows[i]["different_roster"]
            self.assertEqual([w["position"][-1], other["position"][-1]], [pos, pos-3])
            self.assertEqual([w["roster"], other["roster"], other["roster_reads"]], [[], [pet], 0])
            self.assertEqual(w["trace"], other["trace"])
            self.assertIn(["now",64,1], w["reads"])
            self.assertEqual(w["groups"], [-1]*len(w["checks"]))

    def test_only_explicit_previous_state_can_support_reopening(self):
        pair = self.rows[127]["matches"]
        for i in (129,131):
            self.assertEqual(pair, self.rows[i]["matches"])
        self.assertEqual([w["mode"] for w in pair], ["accept", "write_without_ack"])
        self.assertEqual(pair[0]["trace"], pair[1]["trace"])
        self.assertNotEqual(pair[0]["sequence_sha256"], pair[1]["sequence_sha256"])
        for w, j in zip(pair, (0,3), strict=True):
            self.assertEqual(w["previous"], ["trials", 0, j, 2])
            self.assertEqual(w["position"], ["trials", 0, j, 3])
            raw = self.load(w["source"], w["blob"])
            self.assertEqual(audit._at(raw, w["previous"])[-1], w["before"])
            self.assertEqual(w["sequence_sha256"], audit.digest(raw["trials"][0][j]))
        r = self.rows[137]
        self.assertFalse(r["matches"])
        repeat, = r["same_receipt"]
        self.assertEqual([repeat["position"], repeat["trace"]], [["repeat_openings", 0], r["trace"]])
        with self.assertRaises(ValueError):
            audit._category(r, dict(repeat, position=r["position"]))

    def test_compare_matrix_by_supplied_bits_even_without_a_read(self):
        for i, side, stops in [(212,0,[0,1,8,9]), (215,0,[0,1,8,9]), (219,1,[0,2,4,6]), (222,1,[0,2,4,6])]:
            r = self.rows[i]
            w, = r["matches"]
            self.assertEqual(w["position"], ["observations", "2", "matrix", "0", side])
            matrix = [w, *r["different_field30"]]
            self.assertEqual([m["field30"] for m in matrix], list(range(16)))
            self.assertEqual([m["field30"] for m in matrix if m["stop"] == "_rand"], stops)
            for m in matrix:
                self.assertIs(m["field30_read"], True)
                selected = m["field30"] not in stops
                self.assertEqual(m["header"], [0,12,234] if selected else None)
                self.assertEqual(m["selected"] != [-1,-1], selected)
        for i, j, bits, other in [(211,214,2,4), (218,221,1,8)]:
            w, = self.rows[i]["matches"]
            self.assertEqual([w["field30"], self.rows[j]["field30"]], [bits, other])
            self.assertFalse(self.rows[j]["field30_read"])
            self.assertEqual(self.rows[j]["different_field30"], [w])
            self.assertFalse(self.rows[j]["matches"])
            self.assertNotIn("field30_read", w)

    def test_reject_wrong_actor_field_stop_and_duplicate_receipt(self):
        r = self.rows[212]
        w, = r["matches"]
        for change in (dict(before=[[],[],[],True,20]), dict(script="other"), dict(stop="return"),
                       dict(field30=False), dict(field30=16), dict(field30_read=False)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._category(r, dict(w, **change))
        with self.assertRaises(ValueError):
            list(audit._join([r], [w,w]))
        for checks, groups in [([0],[-1]), ([0,1],[-1,1]), ([False,1],[-1,-1])]:
            with self.assertRaises(ValueError):
                audit._scan("a", checks, groups, {"a":[0,1]})

    def test_reject_changed_compact_evidence(self):
        r = self.rows[180]
        w, = r["matches"]
        wanted = {(r["script"], audit.serialize(r["before"]))}
        for key, value in [("stop","_rand"), ("post",[[],[],[4],False,20]), ("selected",[[1,1]]), ("replies",[0])]:
            raw = deepcopy(self.load(w["source"], w["blob"]))
            audit._at(raw, w["position"])[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "changed compact control"):
                list(audit._direct(wanted, lambda name, blob: raw))


if __name__ == "__main__":
    unittest.main()
