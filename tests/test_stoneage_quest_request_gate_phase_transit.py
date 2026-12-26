from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_phase_transit as phase


class GatePhaseTransitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = phase._inputs()
        _, cls.profile, cls.dispatch, _ = cls.inputs
        cls.rows = phase._expected(cls.profile, cls.dispatch)
        with patch.object(phase, "_inputs", return_value=cls.inputs):
            cls.doc = phase.report()

    def test_two_ordinary_and_four_timed_cases_on_every_boundary(self):
        self.assertEqual(self.doc["ordinary_refs"], [4256, 4302])
        self.assertEqual(self.doc["timed_refs"], [4267, 4270, 4306, 4309])
        self.assertEqual(self.doc["offsets"], [0, 1068, 1069, 1596, 1597, 3705, 3706, 4918, 4919, 5399])
        self.assertEqual(self.doc["phases"], [2, 2, 3, 3, 0, 0, 1, 1, 2, 2])
        self.assertEqual(self.doc["classes"], list(range(9)))
        self.assertEqual([self.doc[k] for k in ("drafts", "cases", "matched_landings", "mismatched_zero")],
                         [60, 540, 60, 480])
        self.assertTrue(all(c["by_phase"] == [2, 2, 4, 2] for c in self.doc["cells"]))

    def test_matching_class_updates_role_object_and_both_cell_lists(self):
        cells = {c["ref"]: c for c in self.doc["cells"]}
        self.assertEqual([c["target"][0] for c in cells.values()], [3006, 3011, 3014, 4006, 4011, 4014])
        for ref, _, _, _, code, _, _, attempts in self.rows:
            self.assertEqual(attempts[code], [1, 1, 1, cells[ref]["target"], [0], [1, 2], 1])
            self.assertEqual(cells[ref]["arrival_lists"], [[0], [1, 2]])

    def test_every_wrong_class_including_ordinary_leaves_both_lists_unchanged(self):
        starts = {c["ref"]: c["start"] for c in self.doc["cells"]}
        for ref, _, _, label, code, _, _, attempts in self.rows:
            if ref in self.doc["timed_refs"]:
                self.assertIn((label, code), ((1, 6), (2, 7)))
                self.assertEqual(attempts[3][0], 0)
                self.assertEqual(attempts[label][0], 0)
            else:
                self.assertEqual((label, code), (-1, 3))
            for category, outcome in enumerate(attempts):
                if category != code:
                    self.assertEqual(outcome, [0, None, None, starts[ref], [0, 2], [1], 1])

    def test_positive_clock_control_is_separate_from_the_event_path(self):
        self.assertEqual((self.doc["helper_clock_reads"], self.doc["event_clock_reads"]), (60, 0))
        self.assertFalse(phase.chart._Clock.native_functions & phase._Scene.native_functions)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_reject_changed_class_phase_time_or_partial_grid(self):
        for column, value in ((0, 4309), (1, 1), (2, 0), (3, 1), (4, 7), (5, 0), (6, 1)):
            changed = deepcopy(self.rows)
            changed[0][column] = value
            with self.subTest(column=column), self.assertRaisesRegex(ValueError, "phase transit"):
                phase._collect(changed, self.profile, self.dispatch)
        with self.assertRaises(ValueError):
            phase._collect(self.rows[:-1], self.profile, self.dispatch)

    def test_reject_changed_result_or_occupancy_for_matching_and_wrong_class(self):
        for category, column, value in ((3, 2, 0), (3, 4, [0, 2]), (3, 5, [2]), (3, 6, 2),
                                        (6, 0, 1), (6, 1, 0), (6, 5, [1, 2])):
            changed = deepcopy(self.rows)
            changed[0][-1][category][column] = value
            with self.subTest(category=category, column=column), self.assertRaises(ValueError):
                phase._collect(changed, self.profile, self.dispatch)

    def test_no_fallback_on_changed_input_or_missing_private_data(self):
        with patch.object(phase, "_inputs", return_value=(*self.inputs[:3], "changed")):
            with self.assertRaisesRegex(ValueError, "transit controls"):
                phase.report()
        with TemporaryDirectory() as tmp, patch.object(phase, "_inputs", return_value=self.inputs):
            with self.assertRaisesRegex(ValueError, "missing"):
                phase.report(tmp)


if __name__ == "__main__":
    unittest.main()
