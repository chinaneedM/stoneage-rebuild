from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_courier_materials as lab


class CourierMaterialsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = lab.report()

    def test_raw_comparison_is_not_a_recipe(self):
        doc = self.data
        self.assertEqual((doc["configured_items"], doc["atom_rows"]), (13252, 83))
        self.assertEqual(len(doc["atoms"]), 8)
        self.assertEqual(sum(v[1] for v in doc["atoms"]), 279)
        self.assertEqual(sum(v[2] for v in doc["atoms"]), 58)
        self.assertEqual(doc["outputs"], [[4212, 36, [4212]], [4224, 36, [4224]],
                                          [12874, 1, [12874]], [12879, 1, [12879]]])
        self.assertFalse(any(doc["limits"].values()))

    def test_distinct_inputs_are_not_all_shop_offers(self):
        doc = self.data
        self.assertEqual(doc["absent_from_lists"], [2452, 2454, 2569, 2570, 2571])
        self.assertEqual(doc["indexed_inputs"], [2346, 11800, 11810, 12020, 12040, 12156, 12172, 12212])
        self.assertEqual(set(doc["absent_from_lists"] + doc["indexed_inputs"]),
                         {v for *_, ids in doc["atoms"] for v in ids})
        self.assertEqual(len(doc["links"]), 34)
        self.assertFalse(set(lab.TARGETS) & set(doc["indexed_inputs"]))

    def test_receiver_assignment_and_common_floors(self):
        self.assertEqual(self.data["common"], [
            [4212, 4011, 3011, [1009, 4009]], [4224, 1011, 2011, [1009, 4009]],
            [12874, 3011, 4011, [2009, 3009]], [12879, 2011, 1011, [2009, 3009]]])
        # The fourth village's receiver hints reference other items.
        self.assertEqual(lab.receipt.NUMBERS[4][1], 4224)
        self.assertNotEqual(lab.receipt.NUMBERS[4][1], self.data["common"][0][0])

    def test_formatting_receipt_covers_every_candidate_position(self):
        from tools import stoneage_quest_request_courier_stock as stock
        measured = stock.report()["rows"]
        joins = {(index, n) for _, _, n, index, _, _ in self.data["links"]}
        self.assertEqual(joins, {(r["argument_index"], r["item"]) for r in measured})
        self.assertEqual(len(joins), 21)
        self.assertEqual(len({index for index, _ in joins}), 15)
        self.assertEqual({r["item"]: r["display_price"] for r in measured},
                         {11810: 22, 11800: 26, 12020: 1, 12040: 1, 2346: 30, 12212: 20, 12156: 15, 12172: 15})

    def test_exact_placements_include_two_different_charcoal_counters(self):
        coords = {row[0]: row[2:5] for row in self.data["sites"]}
        self.assertEqual(len(coords), 15)
        self.assertEqual(set(coords), {v[3] for v in self.data["links"]})
        for item, expected in ((12212, [[2009, 27, 34], [3009, 27, 36]]),
                               (11800, [[1009, 27, 17], [4009, 27, 17]])):
            indices = {index for _, _, n, index, _, _ in self.data["links"] if n == item}
            self.assertEqual(sorted(coords[i] for i in indices), expected)

    def test_compare_to_actual_cache_and_independent_teacher_placements(self):
        from tools import stoneage_quest_request_courier_candidates as candidate
        from tools import stoneage_quest_request_courier_skills as skills
        items = {row["item"]: row for row in candidate.report()["rows"]}
        evidence = skills.report()
        self.assertIsNone(evidence["target_skill_assignment"])
        self.assertEqual(set(items), set(lab.TARGETS))
        for n, source, _, floors in self.data["common"]:
            kind, value, indices = lab.TARGETS[n]
            self.assertEqual(items[n]["type"], kind)
            self.assertEqual([v[:2] for v in items[n]["atoms"]], [[i, value] for i in indices])
            self.assertEqual(items[n]["output_gate"], 1)
            role = "cook_teacher" if kind == 20 else "craft_teacher"
            self.assertEqual(floors, sorted(row[1] for row in evidence["teachers"] if row[0] == role))
            self.assertIn(source-2, floors)
            self.assertFalse(set(floors) & {row[0] for row in evidence["matched_sites"]})

    def test_binding_depends_on_argument_digest_and_actual_intersection(self):
        sources = lab._sources()
        stock = deepcopy(sources[1])
        # Keep the same path and floor but break one of two ingredient counters.
        row = stock["npcgen_shop_creation_rows"][91]
        self.assertEqual(row["source_floorid_raw"], 1009)
        row["argument_sha256"] = "0"*64
        _, common = lab._join(stock, lab._offered(stock), lab.SINGLES, sources[4])
        self.assertEqual(common[0][-1], [4009])
        self.assertEqual(common[1][-1], [4009])
        with patch.object(lab, "_sources", return_value=(sources[0], stock, *sources[2:])):
            with self.assertRaises(ValueError):
                lab.report()

    def test_missing_inputs_and_changed_values_fail_closed(self):
        with TemporaryDirectory() as folder, self.assertRaises(ValueError):
            lab.report(Path(folder))
        wrong = deepcopy(lab.SINGLES)
        wrong[0][-1][1] = 12040
        with patch.object(lab, "SINGLES", wrong), self.assertRaises(ValueError):
            lab.report()


if __name__ == "__main__":
    unittest.main()
