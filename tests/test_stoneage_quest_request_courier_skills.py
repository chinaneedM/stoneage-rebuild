from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_courier_skills as skills


class CourierSkillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = skills.report()

    def test_two_rows_share_one_callback(self):
        self.assertEqual(self.data["skill_table_rows"], 147)
        self.assertEqual(self.data["skills"], [[29, 200, 2, 0, 1, 1500], [30, 201, 2, 0, 1, 1000]])
        self.assertTrue(self.data["shared_callback"])
        self.assertFalse(self.data["direct_id_cmp_in_three_merge_functions"])
        self.assertIsNone(self.data["target_skill_assignment"])

    def test_output_flags_are_separate_from_first_input_mode(self):
        self.assertEqual(self.data["items"], [[4212, 2991, 3, 1, 1], [4224, 3003, 3, 1, 1],
                                              [12874, 7607, 20, 0, 1], [12879, 7612, 20, 0, 1]])
        self.assertEqual(self.data["minimum_accepted_inputs"], 2)
        self.assertEqual(self.data["mode_one_if_first_accepted_type"], 20)
        self.assertEqual(self.data["exact_chef_menu_target_overlap"], [])

    def test_only_six_bound_shops_list_both_ids(self):
        rows = self.data["shops"]
        self.assertEqual(len(rows), 21)
        self.assertEqual(self.data["matched_sites"], [
            [1003, 18, 13], [2003, 18, 14], [3003, 16, 13], [4003, 18, 15],
            [10920, 43, 51], [20712, 22, 4]])
        for _, _, _, count, rate, positions, trailing in rows:
            if positions:
                self.assertEqual((positions, rate, trailing), ([count-1, count], 10, 0))
        self.assertEqual([r[:3] for r in rows if r[0] in (5003, 5103, 10920, 20712) and not r[5]],
                         [[5003, 23, 13], [5103, 11, 10], [10920, 41, 51], [20712, 20, 4]])
        self.assertEqual([r[0] for r in rows if r[-1]], [5103])

    def test_unbound_files_do_not_supply_locations(self):
        self.assertEqual(self.data["unbound_count"], 5)
        self.assertEqual(self.data["unbound_prefix"], "filename_numbers_only")
        self.assertEqual([r[:3] for r in self.data["unbound_matches"]], [[7205, 1, 7], [7306, 0, 6]])
        self.assertFalse({7205, 7306}.intersection(r[0] for r in self.data["shops"]))

    def test_menu_centers_and_private_name_match_counts(self):
        self.assertEqual(self.data["mention_and_position_order"], [200, 201])
        self.assertEqual(self.data["mentions"], {"craft_teacher": [17, 1], "cook_teacher": [0, 25]})
        self.assertEqual(self.data["teachers"], [
            ["craft_teacher", 1009, 25, 30, 1, 1], ["craft_teacher", 4009, 25, 30, 1, 1],
            ["cook_teacher", 2009, 13, 14, 1, 1], ["cook_teacher", 3009, 13, 14, 1, 1]])
        self.assertFalse(any(self.data["limits"].values()))

    def test_numeric_token_boundaries_and_trailing_separator(self):
        def parse(cells):
            raw = b"skill_rate:1.0\nmain_msg:fixture\npet_skill:"+cells
            return skills._list(raw, {7, 200, 201, 1200, 1201})

        self.assertEqual(parse(b"1200,1201"), [2, 10, [], 0])
        self.assertEqual(parse(b"7,201,200,"), [3, 10, [3, 2], 1])
        for cells in (b"200", b"7,201", b"7,7", b"7,,200,201", b"799", b"7,+200,201"):
            with self.subTest(cells=cells), self.assertRaises(ValueError):
                parse(cells)

    def test_drift_or_missing_private_file_fails_closed(self):
        for key in ("items", "skills", "teachers", "unbound_matches", "shops"):
            sample = deepcopy(skills.SAMPLES)
            sample[key][0][1] += 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                skills._check(sample)
        with patch.dict(skills.SIGNATURES, {skills.SHOP: "0"*64}), self.assertRaises(ValueError):
            skills.report()
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            skills.report(td)
