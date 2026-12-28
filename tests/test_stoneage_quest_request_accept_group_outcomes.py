from pathlib import Path
import unittest

from tools import stoneage_quest_request_accept_group_outcomes as audit


class AcceptGroupOutcomes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.base = audit.coverage.report()
        cls.inputs = audit._sources()
        cls.records = list(audit._groups(cls.inputs))

    def test_one_row_per_group_and_exceptions_separate(self):
        doc = self.doc
        self.assertEqual(doc["sha256"], "26e0530707981f9d40038c3f4842da9abc1424ebed56b6a3d6e085edd23d7436")
        self.assertEqual(doc["sha256"], audit.digest([doc["entries"], doc["exceptions"]]))
        self.assertEqual(len({audit._key(r) for r in doc["entries"]}), 654)
        self.assertEqual(len(doc["exceptions"]), 15)
        self.assertEqual({r["section_index"] for r in doc["entries"]+doc["exceptions"]}, set(range(494)))
        self.assertEqual(doc["summary"]["with_return"], 115)
        self.assertEqual(doc["summary"]["results"], dict(returned=135, service_stop=141, declined=4,
                         comparison_only=93, opening_only=240, masked=23, redirected=16, before_open=2))
        self.assertFalse(any(doc["limits"].values()))

    def test_all_references_resolve_to_their_own_group(self):
        for r in self.doc["entries"]:
            for ref in r["references"]:
                actual = self.inputs[ref["source"]]["entries"][ref["offset"]]
                self.assertEqual(audit.digest(actual), ref["trace"])
                self.assertEqual(audit._key(r), audit._key(actual))
        for e in self.doc["exceptions"]:
            ref = e["reference"]
            other = self.inputs[ref["source"]]["entries"][ref["offset"]]
            self.assertEqual((audit.digest(other), other["status"]), (ref["trace"], e["hold"]))

    def test_variant_group_does_not_overwrite_input(self):
        summary = self.doc["summary"]
        self.assertEqual((summary["variant_groups"], summary["variant_inputs"]), (23,69))
        pending = set(summary["variant_pending"])
        self.assertEqual(len(pending), 45)
        refs = audit.report(section_index=90)["entries"][0]["references"]
        self.assertEqual([r["result"] for r in refs], ["returned","opening_only","returned"])
        self.assertEqual(len(pending.intersection(r["index"] for r in refs)), 1)
        second = audit.report(section_index=93)["entries"][0]["references"]
        self.assertEqual([r["result"] for r in second], ["returned","opening_only","opening_only"])
        self.assertEqual(sum(r["status"] == "opening_only" for r in self.inputs["outcomes"]["entries"]), 72)

    def test_initial_hold_is_not_after_confirmation(self):
        self.assertEqual(audit.report(section_index=341)["entries"][0]["result"], "before_open")
        self.assertEqual(audit.report(section_index=92)["entries"][1]["result"], "masked")
        data = audit.report(section_index=445)
        self.assertFalse(data["entries"])
        self.assertEqual(data["exceptions"][0]["hold"], "malformed")
        for value in (True, 2.0, -1, 494, "92"):
            with self.assertRaises(ValueError):
                audit.report(section_index=value)

    def test_no_substitution_or_duplicate(self):
        items = self.records
        old, kind, status, refs = items[0]
        for override in (dict(old, group=True), dict(old, section="f"*64), dict(old, number=1000)):
            with self.assertRaises(ValueError):
                audit._join(self.base, [(override,kind,status,refs),*items[1:]], self.inputs["exceptions"]["entries"])
        for change in (items[:-1], items+items[:1]):
            with self.assertRaises(ValueError):
                audit._join(self.base, change, self.inputs["exceptions"]["entries"])

    def test_never_promote_unselected_or_held(self):
        for state in audit.UNSELECTED:
            altered = [(r,k,"returned" if s == state else s,links) for r,k,s,links in self.records]
            with self.assertRaises(ValueError):
                audit._join(self.base, altered, self.inputs["exceptions"]["entries"])
        with self.assertRaises(ValueError):
            audit._join(self.base, self.records, self.inputs["exceptions"]["entries"][:-1])

    def test_position_mismatch_even_with_matching_section(self):
        legacy = self.inputs["legacy"]
        first, *tail = legacy["entries"]
        changed = dict(first, input_index=first["input_index"]+1)
        with self.assertRaises(ValueError):
            list(audit._ordinary(dict(self.inputs, legacy=dict(legacy, entries=[changed,*tail]))))

    def test_documented_totals(self):
        p = Path(__file__).resolve().parents[1]/"docs/continuity/STONEAGE-QUEST-ACCEPT-GROUP-OUTCOMES-20261228.md"
        self.assertIn("\n".join(audit.table(self.doc["entries"])), p.read_text(encoding="utf-8"))
