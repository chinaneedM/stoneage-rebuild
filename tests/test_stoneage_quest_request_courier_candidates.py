from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_courier_candidates as candidates
from tools import stoneage_quest_request_courier_effects as effects


class CourierCandidatesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = candidates.report()
        cls.rows = cls.doc["rows"]
        cls.controls = cls.doc["controls"]

    def test_four_original_target_rows_match_the_second_item_sections(self):
        self.assertEqual([(v["item"], v["line"], v["type"]) for v in self.rows],
                         [(4212, 2991, 3), (4224, 3003, 3), (12874, 7607, 20), (12879, 7612, 20)])
        profiles = effects.report()["profiles"]
        self.assertEqual([v["section_4_5_items"][1] for v in profiles], [12879, 4224, 4212, 12874])
        self.assertEqual({v["item"] for v in self.rows}, {v["section_4_5_items"][1] for v in profiles})
        self.assertEqual((self.doc["loaded_items"], self.doc["dictionary_rows"]), (6, 83))

    def test_sparse_columns_compact_to_three_dictionary_entries(self):
        self.assertEqual([v["source_slots"] for v in self.rows], [[0, 1, 4]]*2+[[0, 1, 2]]*2)
        self.assertEqual([v["atoms"] for v in self.rows], [
            [[62, 10, 0], [34, 10, 0], [29, 10, 1]], [[62, 10, 0], [34, 10, 0], [58, 10, 1]],
            [[52, 69, 0], [79, 69, 0], [71, 69, 0]], [[52, 69, 0], [79, 69, 0], [69, 69, 0]]])

    def test_cached_does_not_mean_allowed_in_both_roles(self):
        all_rows = self.rows+self.controls
        self.assertEqual([v["item"] for v in self.controls], [1, 1287])
        self.assertTrue(all(v["cached"] == 1 and len(v["atoms"]) == 3 for v in all_rows))
        self.assertEqual([(v["input_read"], v["output_gate"]) for v in all_rows],
                         [(1, 1), (1, 1), (0, 1), (0, 1), (1, 0), (0, 0)])
        for v in all_rows:
            self.assertEqual((v["input_read"], v["output_gate"]), (v["canmergefrom"], v["canmergeto"]))

    def test_supplied_counts_are_necessary_control_inputs_only(self):
        self.assertEqual((self.doc["material_reads"], self.doc["output_gates"], self.doc["count_checks"]),
                         (6, 6, 54))
        self.assertEqual(self.doc["count_axes"], dict(supplied_hits=[2, 3, 4], supplied_size=[2, 3, 4]))
        for row in self.rows:
            self.assertEqual(row["count_controls"], [[0, 0, 0], [0, 1, 0], [0, 0, 0]])
        for row in self.controls:
            self.assertEqual(row["count_controls"], [[0, 0, 0]]*3)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_target_changes_and_lost_controls_fail_closed(self):
        for field, bad in (("cached", True), ("input_read", 0), ("output_gate", 0),
                           ("source_slots", [0, 1, 2]), ("count_controls", [[1]*3]*3)):
            changed = deepcopy(self.rows+self.controls)
            changed[0][field] = bad
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "candidate receipts"):
                candidates._collect(changed)
        with self.assertRaisesRegex(ValueError, "candidate receipts"):
            candidates._collect(self.rows)

    def test_different_dictionary_flag_cannot_replace_the_prior_observation(self):
        changed = deepcopy(candidates.SOURCE)
        changed[4212][-1][0][2] = 1
        with patch.object(candidates, "SOURCE", changed), self.assertRaisesRegex(ValueError, "atom values"):
            candidates.report()

    def test_private_request_does_not_fall_back_to_public_rows(self):
        with TemporaryDirectory() as root, self.assertRaisesRegex(ValueError, "missing"):
            candidates.report(root)


if __name__ == "__main__":
    unittest.main()
