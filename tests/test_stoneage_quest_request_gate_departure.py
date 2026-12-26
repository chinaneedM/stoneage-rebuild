from copy import deepcopy
import tempfile
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_departure as step


class GateDepartureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = step.report()
        cls.control, cls.subject = cls.doc["groups"]

    def test_all_directions_omit_origin_terrain(self):
        self.assertEqual([self.doc[k] for k in ("cases", "terrain_queries", "origin_queries")], [16, 28, 0])
        for g in self.doc["groups"]:
            self.assertEqual(len(g["checks_by_direction"]), 8)
            for d, reads in enumerate(g["checks_by_direction"]):
                self.assertNotIn(g["origin"][1:], [p[:2] for p in reads])
                self.assertEqual(len(reads), 3 if d % 2 and reads[0][2] else 1)
            self.assertEqual(sorted(g["before_overlap"]+g["target_rejected"]+g["side_rejected"]), list(range(8)))

    def test_departure_and_reverse_request_are_different(self):
        self.assertEqual((self.subject["ref"], self.subject["origin"]), (1086, [200, 587, 318]))
        self.assertEqual(self.subject["before_overlap"], [0, 6, 7])
        self.assertEqual(self.subject["target_rejected"], [2, 3, 4])
        self.assertEqual(self.subject["checks_by_direction"][0], [[587, 317, 1]])
        self.assertEqual(self.control["checks_by_direction"][4], [[587, 318, 0]])
        self.assertEqual(self.control["before_overlap"], [0, 1, 2, 6, 7])
        self.assertEqual(self.control["target_rejected"], [3, 4])

    def test_diagonals_check_both_sides_after_a_positive_target(self):
        self.assertEqual(self.subject["side_rejected"], [1, 5])
        reads = self.subject["checks_by_direction"]
        self.assertEqual(reads[1], [[588, 317, 1], [588, 318, 0], [587, 317, 1]])
        self.assertEqual(reads[5], [[586, 319, 1], [586, 318, 1], [587, 319, 0]])
        self.assertEqual(reads[7], [[586, 317, 1], [586, 318, 1], [587, 317, 1]])
        self.assertEqual(self.control["side_rejected"], [5])
        self.assertEqual(self.control["checks_by_direction"][5][-1], [587, 318, 0])

    def test_caller_stops_before_query_or_direction_write(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["fixture"]["callback_slot_1"], 0)
        self.assertEqual(self.doc["fixture"]["walk_argument_3"], 0)
        names = step._Step.native_functions
        self.assertTrue({"_CHAR_walk", "_MAP_walkAble", "_MAP_getTileAndObjData", "_MAP_getImageInt"} <= names)
        self.assertFalse({"_CHAR_getSameCoordinateObjects", "__CHAR_setInt", "_MAP_walkAbleFromPoint"} & names)

    def test_reject_changed_read_sequence_or_boundary(self):
        history = step.terrain.report()
        rows = step._expected(step.terrain._targets()[-2:])
        for column, value in ((0, 1085), (1, 6), (2, [[587, 318, 0]]),
                              (2, rows[9][2][:2]), (3, "before_overlap")):
            changed = deepcopy(rows)
            changed[9][column] = value
            with self.subTest(column=column), patch.object(step.terrain, "report", return_value=history), \
                    patch.object(step, "_private", return_value=changed), self.assertRaisesRegex(ValueError, "departure"):
                step.report(".")

    def test_missing_sources_do_not_use_public_evidence(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaisesRegex(ValueError, "missing"):
            step.report(directory)


if __name__ == "__main__":
    unittest.main()
