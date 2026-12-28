"""Keep same-number, foreign and auxiliary write evidence in their own sections."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_flag_writers as audit


class FlagWriters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.blocks = audit.frozen_catalogue()["source_event_blocks"]
        cls.multi = audit.lone.load_report()["sources"]["multi_setters"]

    def test_exact_declaration_census(self):
        s = self.doc["summary"]
        self.assertEqual((s["writers"], s["operands"], s["distinct_flags"], s["multi_writer_flags"]),
                         (76, 79, 61, 14))
        self.assertEqual((s["numbered"], s["numbered_operands"], s["without_declaration"]), (52, 68, [173]))
        self.assertEqual(len(s["paired_flags"]), 29)
        self.assertEqual(s["paired_return_positions"], 57)
        self.assertEqual(s["boundaries"], dict(returned_delta=33, roster_controls=3, service_stop=12,
                         opening_only=4, conflicting_return=5, declined=6, foreign_opening=5,
                         auxiliary_return=2, auxiliary_unverified=6))
        self.assertEqual(Counter(r["scope"] for r in self.rows), dict(same_number=52, foreign=16, auxiliary=8))
        self.assertEqual([r["position"] for r in self.rows],
                         [i for i, b in enumerate(self.blocks) if "EndSetFlg" in b["source_operations"]])
        self.assertEqual(self.doc["sha256"], audit.digest([self.doc["flags"], self.rows]))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_multi_operand_and_different_sources_of_flag_12(self):
        rows = audit.report(flag=12)["entries"]
        self.assertEqual([(r["position"], r["flags"], r["boundary"]) for r in rows],
                         [(1079, [10, 12], "returned_delta"), (1084, [11, 12], "opening_only")])
        self.assertFalse(audit.report(flag=12)["numbered"])
        self.assertEqual(audit.report(flag=11)["positions"], [1084, 1085])
        self.assertEqual(audit.report(flag=11)["entries"][1]["flags"], [11])
        for n in (122, 123):
            e, = audit.report(flag=n)["entries"]
            self.assertEqual((e["position"], e["flags"]), (807, [122, 123]))
            self.assertTrue(e["observed_returns"])

    def test_conflict_is_foreign_even_when_the_request_is_numbered(self):
        row, = audit.report(flag=37)["entries"]
        self.assertEqual((row["number"], row["role"], row["boundary"]), (38, "REQUEST", "conflicting_return"))
        self.assertEqual(audit.report(flag=38)["entries"][0]["boundary"], "service_stop")
        self.assertEqual(sorted(r["flags"][0] for r in self.rows if r["boundary"] == "conflicting_return"),
                         [29, 30, 37, 54, 69])
        self.assertEqual(sorted(r["boundary"] for r in audit.report(flag=54)["entries"]),
                         ["conflicting_return", "declined"])

    def test_stopped_write_has_no_following_state(self):
        stops = [r for r in self.rows if r["boundary"] == "service_stop"]
        self.assertEqual([r["number"] for r in stops if r["interrupted"]["prefix_flags"]], [45])
        self.assertFalse(any("returned" in r or "post" in r["interrupted"] for r in stops))
        self.assertEqual(sorted(r["opening_index"] for r in self.rows if r["boundary"] == "opening_only"),
                         [11, 32, 53, 54])
        # A different interval at this section does not supply this precise opening.
        r, = [r for r in self.rows if r.get("opening_index") == 47]
        self.assertEqual((r["opening_status"], r["boundary"]), ("opening_only", "returned_delta"))

    def test_extra_declarations_are_not_the_paired_trials(self):
        for n in (18, 39, 40, 42, 46):
            pair = audit.report(flag=n)["entries"]
            self.assertEqual(sorted(r["boundary"] for r in pair), ["foreign_opening", "returned_delta"])
            self.assertNotEqual(pair[0]["section"], pair[1]["section"])
        self.assertEqual(audit.report(flag=173)["entries"], [])
        for n in (True, 1.0, -1, "10", 0):
            with self.subTest(n=n), self.assertRaises(ValueError):
                audit.report(flag=n)

    def test_missing_reordered_or_duplicated_operands_are_not_repaired(self):
        multi = deepcopy(self.multi)
        multi[1][2].reverse()
        for wrong in (multi, self.multi[1:], self.multi+self.multi[:1]):
            with self.assertRaises(ValueError):
                audit._declarations(self.blocks, wrong)
        blocks = list(self.blocks)
        blocks[1079] = dict(blocks[1079], end_set_flags=[10])
        with self.assertRaises(ValueError):
            audit._declarations(blocks, self.multi)

    def test_bad_owner_and_false_success_rejected(self):
        entries, _ = audit._declarations(self.blocks, self.multi)
        r = next(r for r in audit.calls.report()["entries"] if r["end_added"] == [11])
        with self.assertRaises(ValueError):
            audit._owner(entries, dict(r, ordinal=0), "same_number")
        with self.assertRaises(ValueError):
            audit._same_number(entries, [dict(r, end_added=[11, 12])], [], [], [])
        row = audit.report(flag=37)["entries"][0]
        row["flags"].clear()
        self.assertEqual(audit.report(flag=37)["entries"][0]["flags"], [37])
