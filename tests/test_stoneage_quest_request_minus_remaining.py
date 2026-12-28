"""A section-level grant cannot confirm a different opening or final choice."""
from copy import deepcopy
from dataclasses import asdict, replace
import unittest

from tools import stoneage_quest_request_minus_remaining as audit


class MinusRemaining(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.parent = audit.positions.report()
        cls.data = audit.remaining.load_report()
        cls.windows = cls.data["windows"]

    def witness(self, index, tag=None):
        op = self.rows[index]
        return next(r for r in op["witnesses"] if
                    (r["tag"] == tag if tag is not None else r["position"] == op["baseline"]))

    def test_scope_and_separate_outcomes(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "aeee04a92840c07ed5f2e05b24b7a23132c4e4e96df4d71354a28b33f9e22320")
        self.assertEqual(self.doc["summary"], dict(
            scripts=14, sections=19, groups=24, observations=152, known_inputs=49, ordinary_known=20,
            ordinary_clears=13, ordinary_insertions=28, different_balance=4,
            excluded=dict(unresolved_dr=45, outside_sections=42), same_selection=138,
            results=dict(complete=91, failed=32, partial=3, blocked=12),
            trials=dict(ordinary=99, factory=13, insert=19, late_word=3, changed=18),
            cleared_slots=179, inserted_slots=133, changed_selection=14, no_selection=2,
            changed_with_insertion=5, changed_cleared_slots=2, changed_inserted_slots=8))
        self.assertEqual(list(self.rows), [0, 1, 4, 5, 6, 7, 8, 9, 85, 87, 89, 179, *range(303, 309),
                                           322, 323, 338, 341, 342, 343])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_original_opening_and_reply_offsets(self):
        sources = {r["index"]: r for r in self.parent["entries"]}
        addresses = set()
        for index, op in self.rows.items():
            self.assertEqual({k: op[k] for k in sources[index]}, sources[index])
            self.assertEqual(op["unknown"], ["now", "end", "field17"])
            self.assertFalse({"post", "inserted", "grant", "outer"} & op.keys())
            for w in op["witnesses"]:
                _, i, _, j = w["position"]
                self.assertNotIn((i, j), addresses)
                addresses.add((i, j))
                win = self.windows[i]
                self.assertEqual(win["path"], op["script"])
                vector = list(audit.remaining.vectors(win["path"]))[j]
                self.assertEqual(w["input_trace"], audit.digest(asdict(vector)))
                self.assertEqual(w["trace"], audit.digest(win["rows"][j]))
                self.assertEqual(w["selection"][:2], [op["selected"]] * 2)
                self.assertEqual(w["same_selection"], w["selection"][2] == op["selected"])
                self.assertEqual(w["input"]["slots"], [[k, item] for k, item in enumerate(vector.ids, 5)])
                self.assertEqual(w["post_slots"], win["rows"][j][-1])
        self.assertEqual(len(addresses), 152)

    def test_only_known_fields_and_unchanged_inputs(self):
        for i, op in self.rows.items():
            w = self.witness(i)
            self.assertEqual(w["trial"], "ordinary")
            self.assertEqual(w["result"], "complete")
            self.assertEqual(w["input"]["slots"], op["before"][0])
            self.assertEqual(w["input"]["level"], op["before"][3])
            self.assertEqual(w["input"]["keyword"], op["ordinal"] if op["keyword"] else 0)
            self.assertEqual(w["differences"], ["gold"] if i in (0, 4, 6, 8) else [])
            self.assertEqual(op["baseline_differences"], w["differences"])
        self.assertEqual([self.rows[0]["fixture_gold"], self.witness(0)["input"]["gold"]], [99, 33])
        self.assertEqual(self.witness(0)["position"], ["windows", 0, "rows", 14])
        self.assertEqual(self.witness(0, "balance-32")["outer"], 0)
        self.assertEqual(self.witness(0, "paid-factory")["writes"], [0])
        self.assertEqual(self.witness(0, "paid-factory")["result"], "failed")

    def test_changed_inventory_and_same_section_different_group(self):
        normal, changed = self.witness(304), self.witness(304, "changed")
        self.assertEqual(normal["post_slots"], changed["post_slots"])
        self.assertEqual(normal["removed"], [[5, 2249]])
        self.assertEqual(changed["removed"], [[5, 2252]])
        self.assertEqual(changed["selection"], [[0, 2], [0, 2], [0, 5]])
        self.assertFalse(changed["same_selection"])
        self.assertEqual(self.witness(179, "arrives")["selection"][2], [-1, -1])
        self.assertEqual(self.witness(179, "removed")["added"], [[5, 2480]])
        self.assertTrue(self.witness(1, "changed")["same_selection"])
        self.assertNotEqual(self.witness(1, "changed")["input"]["slots"],
                            self.witness(1, "changed")["confirmation_slots"])

    def test_partial_grants_and_late_keyword(self):
        for index, count in ((341, 3), (342, 2), (343, 2)):
            partial, = [w for w in self.rows[index]["witnesses"] if w["result"] == "partial"]
            self.assertEqual([partial["outer"], partial["grant"], partial["removed"]], [1, 0, []])
            self.assertEqual(len(partial["added"]), count)
            self.assertEqual(len(partial["requested"]), count+1)
        self.assertEqual(self.witness(85, "late-1")["late_word"], 2)
        self.assertEqual(self.witness(85, "late-1")["selection"][2], [1, 1])
        self.assertEqual(self.witness(85, "duplicates-1")["removed"], [[5, 2708], [6, 2708]])
        self.assertEqual(self.witness(85, "insert-1")["post_slots"], [])

    def test_reject_wrong_owner_keyword_or_slot(self):
        v = list(audit.remaining.vectors(self.windows[10]["path"]))[1]
        with self.assertRaises(ValueError):
            audit._witness(self.rows[338], v, self.windows, 10, 1)
        word = list(audit.remaining.vectors(self.windows[9]["path"]))[2]
        with self.assertRaises(ValueError):
            audit._witness(self.rows[85], replace(word, keyword=2), self.windows, 9, 2)
        fields = audit.remaining._fields(deepcopy(self.windows[9]["rows"][2]))
        fields["cleared"] = [6]
        with self.assertRaises(ValueError):
            audit._effects([[5, 2708]], fields)
        parent = deepcopy(self.parent)
        parent["entries"][0]["input_index"] = 1
        parent["sha256"] = audit.digest([parent["entries"], parent["controls"]])
        with self.assertRaises(ValueError):
            audit._join(parent, self.data)
