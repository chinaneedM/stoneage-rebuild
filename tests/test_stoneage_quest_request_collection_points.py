import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collection_points as points


class CollectionOperandsTests(unittest.TestCase):
    def test_all_four_static_neighborhoods_preserve_argument_order_and_initial_approach(self):
        report = points.report()
        self.assertIsNone(report["chosen"])
        self.assertFalse(any(report["limits"].values()))
        locations = report["locations"]
        self.assertEqual([row["initial"] for row in locations], [False, False, False, True])
        self.assertEqual([row["operand"] for row in locations],
                         [(4000, 53, 101), (2000, 44, 39), (5105, 14, 3), (6000, 58, 44)])
        self.assertEqual([len(row["facing_neighbors"]) for row in locations], [4, 4, 5, 7])
        self.assertIn([58, 45, 0], locations[-1]["facing_neighbors"])
        for row in locations:
            _, x, y = row["operand"]
            for a, b, direction in row["facing_neighbors"]:
                self.assertEqual((x-a, y-b), points.walk.base.walk.DIRECTIONS[direction])
                self.assertEqual(max(abs(a-x), abs(b-y)), 1)

    def test_facing_change_with_same_total_is_rejected(self):
        with patch.dict(points.FACING, {5105: (0, 1, 2, 3, 4)}), self.assertRaises(ValueError):
            points.report()

    def test_static_actors_and_triggers_can_invalidate_a_center_or_neighbor(self):
        for alien in ((4000, 53, 101), (5105, 14, 4)):
            with patch.object(points, "_occupied", return_value={(6000, 58, 44), alien}):
                with self.assertRaises(ValueError):
                    points.report()

    def test_missing_private_profile_cannot_fall_back_to_public_measurements(self):
        with patch.object(points, "checked", side_effect=ValueError("missing mapset")), \
                self.assertRaisesRegex(ValueError, "missing mapset"):
            points._measure(".", points.retry.POINTS)
