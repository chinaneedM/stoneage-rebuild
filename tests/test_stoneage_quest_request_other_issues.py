"""Source-address boundaries for the 24 REQUESTs outside known intervals."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_other_issues as audit


class OtherIssues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.blocks = audit.frozen_catalogue()["source_event_blocks"]
        cls.single = audit.pairs.report()["entries"]
        cls.multi = audit.multiple.report()["entries"]
        cls.owners = audit._remaining(cls.blocks, cls.single, cls.multi)

    def test_exact_section_complement_and_receipts(self):
        self.assertEqual(self.doc["summary"], dict(sections=24, numbers=23, files=9,
                         phases={"1": 15, "2": 7, "3": 2}, active_added=23, conflicts=[38],
                         predecessors=3, inserted=6, cleared=3))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(audit.digest(self.rows), self.doc["sha256"])
        self.assertEqual(self.doc["sha256"], "32bdd8bbb59d4be31648decc5eabc5d377d3fdaa0b971a40322948f7ec57a3e7")
        self.assertEqual({(r["script"], r["ordinal"]) for r in self.rows}, self.owners.keys())
        docs = {m.NAME: m.load_report() for m in {case[0] for case in audit._cases()}}
        for r in self.rows:
            b = self.blocks[r["catalogue_index"]]
            self.assertEqual((b["raw_type"], b["event_number"], b[audit.SECTION]), ("REQUEST", r["number"], r["section"]))
            raw = audit.multiple._at(docs[r["source"]], r["position"])
            self.assertEqual((audit.digest(raw), raw["post"]), (r["trace"], r["post"]))
            phase, index, n = r["take_call"]
            self.assertEqual(raw["selected"][phase], [r["ordinal"], r["group"]])
            self.assertEqual(dict(raw["changes"])[phase][index], ["take", n])
            self.assertEqual(r["active_added"], [] if n == 38 else [n])
            if r["previous"]:
                prev = audit.multiple._at(docs[r["source"]], r["previous"]["position"])
                self.assertEqual((audit.digest(prev), prev["post"]), (r["previous"]["trace"], r["before"]))

    def test_conflict_retains_both_37_bits_and_no_38(self):
        row, = (r for r in self.rows if r["number"] == 38)
        self.assertEqual((row["position"], row["take_call"]), (["observations", "prefix", 1], [1, 3, 38]))
        self.assertEqual(row["changes"][0][1][-3:], [["take", 38], ["clear", 38], ["finish", 37]])
        self.assertEqual((row["before"][1:3], row["post"][1:3], row["overlap"]), ([[37], []], [[37], [37]], [37]))
        self.assertEqual((row["removed"], row["added"], row["reused_slots"]), ([[5, 2687]], [[5, 2697]], [5]))
        bad = deepcopy(row)
        bad["post"][1] = [38]
        with self.assertRaises(ValueError):
            audit._check(self.blocks[row["catalogue_index"]], row["before"], bad)

    def test_station_replacement_is_not_the_carried_request(self):
        extra, carried = (r for r in self.rows if r["number"] == 31)
        self.assertEqual((extra["ordinal"], extra["before"][0], extra["requested"]), (1, [], [2517]))
        self.assertEqual((carried["ordinal"], carried["before"][0][-1], carried["requested"]), (2, [10, 2517], []))
        self.assertEqual(carried["previous"]["position"], ["observations", "chain", 6])
        with self.assertRaises(ValueError):
            audit._check(self.blocks[extra["catalogue_index"]], carried["before"], carried)

    def test_unrelated_positions_cannot_supply_the_issue(self):
        for n, replacement in ((6, ["6", "held"]), (54, ["carried_54"]), (44, ["trials", "14", 0])):
            case, = (c for c in audit._cases() if c[1] == n)
            wrong = (*case[:4], replacement, case[-1])
            with self.subTest(number=n), self.assertRaises(ValueError):
                audit._entry(wrong, self.owners, case[0].load_report())
        multi = deepcopy(self.multi)
        multi[0]["request"] = [self.rows[0]["script"], self.rows[0]["ordinal"]]
        with self.assertRaises(ValueError):
            audit._remaining(self.blocks, self.single, multi)

    def test_reject_wrong_call_phase_selection_and_start(self):
        row, = (r for r in self.rows if r["number"] == 30)
        block = self.blocks[row["catalogue_index"]]
        for field, value in (("selected", [[7, 1]]*5), ("replies", [32, 32, 4, True]),
                             ("changes", [[1, row["changes"][0][1]]]),
                             ("changes", [[3, [["take", 30], ["create"], ["insert"]]]])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit._check(block, row["before"], dict(row, **{field: value}))
        with self.assertRaises(ValueError):
            audit._check(block, [[], [30], [4], 1, 20], row)

    def test_parallel_mail_copy_is_checked_but_not_double_counted(self):
        docs = {m: m.load_report() for m in {case[0] for case in audit._cases()}}
        docs[audit.lone]["observations"]["writers"]["37/0"]["post"][2] = []
        with self.assertRaisesRegex(ValueError, "mail receipt"):
            audit._review(self.owners, docs)
        self.assertEqual(audit.report(), self.doc)


if __name__ == "__main__":
    unittest.main()
