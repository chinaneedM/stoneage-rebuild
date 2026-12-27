from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_contact as c


class RoomContactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = c.report()
        cls.rows = cls.result["rows"]
        cls.poses = cls.result["poses"]

    def test_includes_each_input_and_one_character_at_six_volume_values(self):
        samples = list(c._samples())
        self.assertEqual((len(samples), len({x[0] for x in samples})), (59, 59))
        self.assertEqual([x[1].decode("cp950") for x in samples[-6:]], ["好"]*6)
        self.assertEqual([x[3:] for x in samples[-6:]], [(3, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5)])
        self.assertEqual(self.result["trials_per_pose"], [10, 1, 1, 36, 5, 3, 2, 1])
        self.assertEqual(self.result["trials"], 2832)
        self.assertIsNone(self.result["selected"])
        self.assertFalse(any(self.result["limits"].values()))

    def test_adjacent_and_two_steps_are_distinct(self):
        for row in self.rows:
            for pose, trials in zip(self.poses[row["floor"]], row["scans"], strict=True):
                role, _, _, distance, _ = pose
                first = row["chain"][0][2] if role == "shared" else 3
                if distance == 1:
                    self.assertTrue(all(t[2] == [first] for t in trials))
                if distance == 2:
                    self.assertEqual([t[2] for t in trials], [[], []]+[[first]]*6)
                    self.assertEqual([t[0] for t in trials[:2]], [2, 9])

    def test_distant_callbacks_do_not_open_parameters(self):
        for row in self.rows:
            for pose, trials in zip(self.poses[row["floor"]], row["scans"], strict=True):
                role, _, _, distance, moves = pose
                if distance <= 2:
                    continue
                self.assertTrue(moves)
                self.assertEqual([t[0] for t in trials], [2, 9, 25, 49, 81, 121, 169, 225])
                self.assertTrue(all(t[2] == [] and t[-1] == "return" for t in trials))
                for actor in ([1, 2] if role == "shared" else [3]):
                    self.assertNotIn(actor, trials[distance-1][1])
                    self.assertIn(actor, trials[distance][1])

    def test_larger_scan_can_pass_shop_before_target(self):
        for row in self.rows:
            if row["floor"] != 4014:
                continue
            front = row["chain"][0][2]
            group = row["scans"][6]
            self.assertEqual(self.poses[4014][6][1:4], [[18, 16], 2, 1])
            self.assertEqual(group[0][1], [front])
            self.assertEqual(group[4][1], [3, front])
            self.assertEqual(group[5][1], [4, 3, front])
            self.assertEqual(group[4][2:], group[5][2:])

    def test_both_initial_orders_and_separate_pose_controls(self):
        self.assertEqual([r["chain"][0][2] for r in self.rows], [1, 1, 2, 2])
        self.assertEqual(sum(p[4] is None for poses in self.poses.values() for p in poses), 7)
        self.assertEqual(self.result["result_counts"], [[1, 0, 354, 354, 944], [2, 66, 48, 48, 192],
                                                        [3, 472, 0, 0, 0], [4, 236, 0, 0, 0], [5, 118, 0, 0, 0]])
        self.assertEqual(sum(sum(r[1:]) for r in self.result["result_counts"]), self.result["trials"])

    def test_reject_changed_terminal_result_and_missing_source(self):
        changed = deepcopy(self.rows)
        changed[0]["scans"][7][0][2] = [1]
        with self.assertRaises(ValueError):
            c._check(changed, {})
        with TemporaryDirectory() as path, self.assertRaises((FileNotFoundError, ValueError)):
            c.report(path)

    def test_reject_boolean_reader_in_a_later_sample_of_the_same_radius(self):
        trial = c.dispatch._trial

        def changed(*args, **kwargs):
            result = trial(*args, **kwargs)
            if kwargs["text"] == b"hello" and result[2] == [1]:
                result[2] = [True]
            return result

        with patch.object(c.dispatch, "_trial", side_effect=changed), \
             self.assertRaisesRegex(ValueError, "text outcome changed in same group"):
            c.report()


if __name__ == "__main__":
    unittest.main()
