"""Guard source attribution, quantity syntax, callback order and item-scoped totals."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_item_effects as audit


class ItemEffects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.original = audit.returns.report()["entries"]
        cls.sources = audit._sources()

    def at(self, i):
        return [r for r in self.rows if r["index"] == i]

    def test_addresses_and_conservation(self):
        self.assertEqual(self.doc["summary"], dict(
            positions=136, sections=110, debit_sections=72, grant_sections=101,
            removal=dict(cleared=42, retained=52, not_declared=42),
            insertion=dict(inserted=121, full_bag=2, factory_fault=1, insert_fault=1, not_declared=11),
            requested=141, insertion_calls=140, inserted=137, cleared=75, net_slots=62, reused=40,
            out_of_order=6, grant_context_differs=18, same_id_present=25,
            retained_with_grant=48, requests_without_insert=4))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertFalse(any(self.doc["limits"].values()))
        for row, original in zip(self.rows, self.original, strict=True):
            self.assertTrue(all(row[k] == original[k] for k in ("source", "blob", "position", "section", "trace")))
            self.assertEqual(len(row["final"])-len(row["initial"]), len(row["added"])-len(row["removed"]))
        with self.assertRaises(ValueError):
            audit._summary(self.rows + self.rows[:1])

    def test_four_matching_matrix_traces_have_different_declarations(self):
        group = [self.at(i)[0] for i in (158, 163, 168, 173)]
        self.assertEqual([r["position"][-1] for r in group], [57, 60, 63, 66])
        self.assertEqual(len({r["trace"] for r in group}), 1)
        self.assertEqual(len({r["script"] for r in group}), 4)
        self.assertTrue(all(r["debit"]["terms"] == [[2515, 1]] for r in group[:3]))
        self.assertIsNone(group[-1]["debit"])
        for row in group:
            self.assertEqual((row["initial"], row["final"]), ([[5, 2515]], [[5, 2515], [6, 2516]]))

    def test_declared_sequence_is_not_sorted_slot_order(self):
        r, = self.at(14)
        self.assertEqual(r["cleared"], [7, 5, 6])
        self.assertEqual(r["reused_slots"], [5])
        self.assertEqual(r["debit"]["terms"], [[2464, None], [2466, None], [2463, None]])
        self.assertEqual(r["removal"]["matching_projections"], [0, 1])
        r, = self.at(24)
        self.assertEqual((r["removed"], r["added"]), ([[6, 2425], [7, 2424]], []))
        self.assertEqual(len({tuple(r["cleared"]) for r in self.at(57)}), 6)

    def test_quantity_and_retained_units_are_independent(self):
        r, = self.at(15)
        self.assertEqual(r["grant"]["terms"], [[2467, None], [2484, None]])
        self.assertEqual(r["added"], [[6, 2467], [7, 2484]])
        self.assertEqual(r["removal"]["matching_projections"], [0])
        self.assertEqual(r["initial"], [[5, 2465]])
        self.assertEqual(r["final"][0], [5, 2465])
        self.assertEqual(self.at(21)[0]["requested"], [2414, 2414])
        self.assertEqual(self.at(18)[0]["requested"], [2417]*15)
        for r in self.at(17):
            self.assertEqual((r["debit"]["terms"], r["removed"]), ([[2417, 15]], []))
            self.assertEqual(r["removal"]["available"], [[2417, 15]])
            self.assertEqual(r["removal"]["projected_clears"], [[], list(range(5, 20))])
            self.assertEqual(r["insertion"]["case"], "full_bag")

    def test_scoped_totals_ignore_other_items_in_the_same_receipt(self):
        for item, expected in [(2414, (6, 5, 5, 2)), (2417, (3, 15, 15, 0)),
                               (2418, (2, 2, 0, 0)), (2517, (3, 3, 1, 0)), (2603, (4, 0, 0, 4))]:
            result = audit.report(item=item)
            self.assertEqual(tuple(result[k] for k in ("positions", "requested", "inserted", "removed")),
                             expected, item)
        r, = [r for r in audit.report(item=2515)["entries"] if r["index"] == 153]
        self.assertEqual(r["roles"], ["debit", "grant"])
        self.assertEqual((r["initial"], r["final"]), ([[5, 2515]], [[5, 2515], [6, 2515]]))
        for item in (True, "2417", 2417.0, -1, 0, 99999999):
            with self.subTest(item=item), self.assertRaises(ValueError):
                audit.report(item=item)

    def test_wrong_owner_quantity_and_order_fail(self):
        raw = next(r for r in self.original if r["index"] == 14)
        give, take = audit._operands(raw, self.sources)
        for patch in ({"section": "0"*64}, {"ordinal": True}, {"number": True}):
            with self.assertRaises(ValueError):
                audit._operands(dict(raw, **patch), self.sources)
        for terms in (list(reversed(take["terms"])), [[v, 1] for v, q in take["terms"]]):
            with self.assertRaises(ValueError):
                audit._debit(raw, dict(take, terms=terms))
        wrong = deepcopy(raw)
        wrong["before"][0].pop()
        with self.assertRaises(ValueError):
            audit._debit(wrong, take)
        with self.assertRaises(ValueError):
            audit._grant(dict(raw, requested=[2466]), give)

    def test_fault_calls_and_slot_reuse_are_not_interchangeable(self):
        by_control = {r["control"]: r for r in self.at(177)}
        self.assertEqual(by_control["factory"]["insertion"]["calls"], ["create"])
        self.assertEqual(by_control["insert"]["insertion"]["calls"], ["create", "insert"])
        self.assertEqual(by_control["normal"]["added"], [[10, 2517]])
        original = next(r for r in self.original if r["index"] == 177 and r["control"] == "factory")
        with self.assertRaises(ValueError):
            audit._row(dict(original, control="insert"), self.sources)
        reused = next(r for r in self.original if r["index"] == 14)
        with self.assertRaises(ValueError):
            audit._row(dict(reused, reused_slots=[]), self.sources)
