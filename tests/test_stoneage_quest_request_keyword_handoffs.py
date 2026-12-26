from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_keyword_handoffs as audit


class KeywordHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(audit, "sources", side_effect=AssertionError("private inputs")):
            cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.original = {audit._key(r): r for r in audit.keywords.report()["entries"]}

    def test_all_directed_pairs_without_collapsing_equal_items(self):
        expected = {(s, t) for s, a in self.original.items() for t, b in self.original.items()
                    if a["credit_id"] == b["debit_id"]}
        self.assertEqual(len(self.rows), 88)
        self.assertEqual({(tuple(e["upstream"]), audit._key(e)) for e in self.rows}, expected)
        self.assertEqual(self.doc["summary"], dict(
            candidates=88, item_intersection=22, upstream_sections=44, downstream_sections=44,
            counts=dict(selected=66, redirected=22), removed=66, inserted=66,
            relations=dict(same_input=64, carried_2=2, carried_17=11, without_17=11)))
        self.assertEqual(set(Counter(e["debit_id"] for e in self.rows).values()), {4})
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(audit.digest(self.rows), self.doc["entries_sha256"])
        self.assertLess(len(audit.serialize(self.doc)), 85000)

    def test_no_inventory_or_flag_substitution(self):
        for row in self.rows:
            a, b = self.original[tuple(row["upstream"])], self.original[audit._key(row)]
            self.assertEqual(a["section"], row["upstream_section"])
            self.assertEqual(b["section"], row["section"])
            self.assertEqual(row["before"], a["post"])
            self.assertEqual(row["matched_input"], a["post"] == b["before"])
            self.assertEqual(row["post"][1:], a["post"][1:])
            self.assertEqual(audit.keywords.old._post(audit._start(row["before"])), a["post"])
            if row["matched_input"]:
                self.assertTrue(all(row[k] == b[k] for k in audit.keywords.COLUMNS))

    def test_effect_only_at_the_selected_destination(self):
        for r in self.rows:
            self.assertEqual(r["header"], [0, 4, 231])
            self.assertEqual(r["outer"], 1)
            if r["status"] == "selected":
                self.assertEqual(r["selected"], [r["ordinal"], 1])
                self.assertEqual(r["cleared"], [5])
                self.assertEqual(r["inserted"], [5])
                self.assertEqual(r["post"][0], [[5, r["credit_id"]]])
                self.assertEqual(r["ops"], [["remove"], ["create"], ["insert"]])
                if r["relation"] == "carried_2":
                    self.assertEqual(r["post"][2], [2])
            else:
                self.assertEqual(r["post"], r["before"])
                self.assertIsNone(r["grant"])
                self.assertFalse(r["ops"] or r["credit"] or r["cleared"] or r["inserted"])

    def test_marker_17_changes_selection_in_both_directions(self):
        for relation, target, incoming in (("carried_17", 0, [17]), ("without_17", 4, [])):
            runs = [e for e in self.rows if e["relation"] == relation]
            self.assertEqual(sorted(e["selected"] for e in runs), [[target, i] for i in range(2, 13)])
            for e in runs:
                self.assertEqual(e["before"][2], incoming)
                self.assertNotEqual(e["selected"][0], e["ordinal"])
                if relation == "carried_17":
                    old = self.original[audit._key(e)]["controls"]["with17"]
                    self.assertEqual(e["before"], old["before"])
                    self.assertTrue(all(e[k] == old[k] for k in audit.keywords.COLUMNS))
                else:
                    self.assertEqual(e["checks"].count(e["ordinal"]), 1)

    def test_bad_state_cannot_be_repacked_as_a_valid_start(self):
        for post in ([[[6, 2500]], [], [], 1, 20], [[[5.0, 2500]], [], [], 1, 20],
                     [[[5, 2500]], [2], [2], 1, 20], [[[5, 2500]], [], [], True, 20]):
            with self.assertRaises(ValueError):
                audit._start(post)
        rows = list(self.original.values())
        with self.assertRaises(ValueError):
            audit._edges(rows[:-1] + rows[:1])

    def test_no_added_flag_or_invented_fallback_reward(self):
        for relation, field, value in (("without_17", "credit", [2479]), ("carried_2", "inserted", [6]),
                                       ("carried_17", "outer", 0), ("same_input", "grant", True)):
            row = next(r for r in self.rows if r["relation"] == relation)
            a, b = self.original[tuple(row["upstream"])], self.original[audit._key(row)]
            bad = dict(row, **{field: value})
            with self.assertRaises(ValueError):
                audit._project(a, b, [bad[k] for k in audit.keywords.COLUMNS])
        altered = deepcopy(self.doc)
        next(r for r in altered["entries"] if r["relation"] == "without_17")["before"][2] = [17]
        with patch.object(audit, "_load", return_value=altered), self.assertRaises(ValueError):
            audit.report()


if __name__ == "__main__":
    unittest.main()
