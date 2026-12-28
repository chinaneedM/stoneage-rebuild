"""Joint REQUEST openings never inherit a sibling's reply or item outcome."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_joint_openings as audit


class JointOpenings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.refs = audit.conditions.request_index()["requests"]
        cls.first = audit.conditions.load_report()
        cls.groups = audit.conditions._resolve(cls.refs, cls.first["supplements"])
        cls.matrix = audit.branches.load_report()["observations"]["2"]["matrix"]

    def test_three_distinct_positions_and_priority(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["summary"], dict(
            joint=11, numbered=4, scripts=9, first_selected=11, joint_traces=7, singles=22,
            differences=dict(end=17, field30=4, level=1), receipt_addresses=22, same_joint_reply_inputs=0,
            matrix_cells=32, matrix_both=8, matrix_exact=6, matrix_exact_joint=2))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([(r["index"], *[s["index"] for s in r["singles"]]) for r in self.rows.values()],
                         [(46, 40, 43), (57, 47, 52), (64, 58, 61), (77, 71, 74), (90, 78, 84),
                          (97, 91, 94), (105, 101, 103), (110, 106, 108), (216, 210, 213),
                          (223, 217, 220), (284, 277, 279)])
        for r in self.rows.values():
            self.assertFalse({"receipt", "post", "replies", "inserted", "requested"} & r.keys())
            self.assertEqual([s["group"] for s in r["singles"]], [1, 2])
            for s in [r, *r["singles"]]:
                self.assertEqual(s["position"], ["observations", s["index"]])
                raw = self.first["observations"][s["index"]]
                self.assertEqual(s["trace"], audit.digest(raw))
                self.assertEqual(raw, [s["selected"], "return", r["header"], r["number"] == 2, None])
                self.assertEqual(s["true_groups"], [s["group"]] if s["group"] else [1, 2])
                self.assertEqual(s["selected"], [r["ordinal"], s["true_groups"][0]])

    def test_original_reply_inputs_distinct_from_joint(self):
        diffs = Counter()
        for r in self.rows.values():
            for s in r["singles"]:
                c = s["receipt"]
                raw = audit._at(audit._load(c["source"], c["blob"]), c["position"])
                self.assertEqual(audit.digest(raw), c["trace"])
                self.assertEqual(c["selected"][c["replies"].index(4)+1], s["selected"])
                self.assertEqual([0, *c["headers"][0]], r["header"])
                self.assertNotEqual([c["before"], c["field30"]], [r["before"], r["field30"]])
                diffs[tuple(c["differences"])] += 1
        self.assertEqual(diffs, {("slots", "end", "level"): 4, ("end",): 13, ("level",): 1, ("field30",): 4})
        r = self.rows[284]
        self.assertEqual(r["before"], [[], [], [4, 32, 33, 34], 35, 20])
        self.assertEqual([s["differences"] for s in r["singles"]], [["end"], ["level"]])
        self.assertTrue(all(s["receipt"]["requested"] == [2603] for s in r["singles"]))

    def test_both_field_bits_and_external_matrix_indices(self):
        for pos, col, bits, masks in ((216, 0, 6, [6, 7, 14, 15]), (223, 1, 9, [9, 11, 13, 15])):
            r = self.rows[pos]
            self.assertEqual(r["field30"], bits)
            self.assertEqual([c["field30"] for c in r["matrix"] if c["true_groups"] == [1, 2]], masks)
            self.assertEqual(Counter(tuple(c["selected"]) for c in r["matrix"]),
                             {(2, 1): 8, (2, 2): 4, (-1, -1): 4})
            for c in r["matrix"]:
                value = c["field30"]
                self.assertEqual(c["position"], ["observations", "2", "matrix", str(value), col])
                self.assertEqual(c["trace"], audit.digest(self.matrix[str(value)][col]))
                self.assertEqual(c["conditions_index"] == pos, value == bits)
                if value in masks:
                    self.assertEqual(c["selected"], [2, 1])
                self.assertFalse({"replies", "post", "inserted"} & c.keys())

    def test_equal_trace_does_not_authorize_a_site_or_group_swap(self):
        for left, right in ((46, 77), (64, 97), (105, 110), (216, 223)):
            a, b = self.rows[left], self.rows[right]
            self.assertEqual(a["trace"], b["trace"])
            self.assertNotEqual(a["script"], b["script"])
            with self.assertRaises(ValueError):
                audit._bind(a, b)
            with self.assertRaises(ValueError):
                audit._bind(a, a["singles"][0])
        a, b = self.rows[64], self.rows[97]
        self.assertEqual(a["singles"][0]["receipt"]["trace"], b["singles"][0]["receipt"]["trace"])
        record, = (v for v in audit.anonymous.report()["entries"] if v["key"] == a["key"] and v["group"] == 1)
        alt = dict(record, position=b["singles"][0]["receipt"]["position"])
        with self.assertRaises(ValueError):
            audit._single(a, a["singles"][0], alt, audit._load)

    def test_reject_later_selection_early_change_and_wrong_field(self):
        for col, value in ((0, [2, 2]), (0, [2, True]), (3, 1), (4, [])):
            doc = deepcopy(self.first)
            doc["observations"][216][col] = value
            with self.assertRaises(ValueError):
                audit._inputs(self.refs, self.groups, doc)
        r = self.rows[216]
        for value in (6, 15):
            matrix = deepcopy(self.matrix)
            matrix[str(value)][0][0] = [2, 2]
            with self.assertRaises(ValueError):
                audit._matrix(r, r["singles"], self.groups[r["key"]], matrix)
        changed = audit.report()
        changed["entries"][0]["singles"][0]["receipt"]["position"].clear()
        self.assertEqual(audit.report(), self.doc)


if __name__ == "__main__":
    unittest.main()
