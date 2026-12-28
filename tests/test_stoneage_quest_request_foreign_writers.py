"""Alternate flag declarations keep their own input and physical scan addresses."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_foreign_writers as audit


class ForeignWriters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.rows = cls.doc["entries"]
        cls.raw = audit.minus.collect()

    def test_five_selected_declarations_without_return_evidence(self):
        self.assertEqual(self.doc["summary"], dict(flags=[18, 39, 40, 42, 46], selected=5,
                         distinct_inputs=2, distinct_scans=2, finish_observed=0, post_observed=0))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(len({r["section"] for r in self.rows}), 5)
        self.assertEqual(len({r["condition_sha256"] for r in self.rows[1:]}), 1)
        self.assertEqual(len({r["trace"] for r in self.rows[1:]}), 1)
        self.assertEqual(self.doc["sha256"], audit.digest({k: v for k, v in self.doc.items() if k != "sha256"}))
        for r in self.rows:
            self.assertEqual((r["number"], r["status"], r["selected"]), (-1, "opening_only", [r["ordinal"], 1]))
            self.assertEqual(r["paired"]["event_number"], r["flag"])
            self.assertNotEqual(r["paired"]["section_sha256"], r["section"])
            self.assertNotIn("post", r)

    def test_input_and_scan_indices_are_not_interchangeable(self):
        blocks = audit.frozen_catalogue()["source_event_blocks"]
        addresses = [(432, 159, 162), (871, 294, 299), (872, 295, 300), (873, 296, 301), (874, 297, 302)]
        for row, (i, a, b) in zip(self.rows, addresses, strict=True):
            self.assertEqual((row["catalogue_index"], row["input_position"], row["position"]),
                             (i, ["inputs", a], ["scans", b]))
            self.assertEqual((blocks[i][audit.SECTION], blocks[i]["end_set_flags"]), (row["section"], [row["flag"]]))
            self.assertEqual(self.raw["inputs"][a], [[2465], [], [], 1] if i == 432 else [[], [], [], 140])
            scan = self.raw["scans"][b]
            self.assertEqual(scan, [[0, 1, 2, 3] if i == 432 else [0], 1, [0, 12, 235], []])
            self.assertEqual(row["trace"], audit.digest(scan))

    def test_adjacent_declaration_cannot_borrow_results(self):
        self.assertEqual(self.doc["adjacent"], dict(paired_grant=187, alternate_grant=188,
                         paired_conversations=10, alternate_conversations=0, alternate_inventory_observations=0))
        real = audit.batches.coverage()
        for key, value in (("ordinal", 2), ("number", 18), ("section", self.rows[0]["paired"]["section_sha256"]),
                           ("conversations", 10), ("inventory", 1), ("kind", "actor")):
            altered = deepcopy(real)
            next(row for row in altered["entries"] if row["index"] == 188)[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit._adjacent(self.rows[0], altered)

    def test_wrong_inputs_redirects_and_sections(self):
        targets = audit.minus._targets()
        candidates = {(r["script"], r["ordinal"]): r for r in self.rows}
        for key, i, field, value in (("inputs", 294, 3, 139), ("scans", 162, 0, [0, 1, 2]),
                                     ("scans", 299, 2, [0, 32, 235])):
            raw = deepcopy(self.raw)
            raw[key][i][field] = value
            with self.subTest(index=i), self.assertRaises(ValueError):
                audit._openings(candidates, raw, targets)
        changed = deepcopy(targets)
        row = self.rows[1]
        changed[row["script"], row["ordinal"]]["section"] = self.rows[2]["section"]
        with self.assertRaises(ValueError):
            audit._openings(candidates, self.raw, changed)

    def test_rehashed_equal_trace_swap_and_fabricated_return(self):
        for key, value in (("input_position", ["inputs", 295]), ("position", ["scans", 300]),
                           ("ordinal", False), ("section", self.rows[2]["section"]), ("flag", 40),
                           ("finish_observed", True), ("post_observed", True), ("post", self.rows[1]["before"])):
            altered = audit.report()
            altered["entries"][1][key] = value
            del altered["sha256"]
            altered["sha256"] = audit.digest(altered)
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit.verify(altered)
        self.assertEqual(audit.report(), self.doc)


if __name__ == "__main__":
    unittest.main()
