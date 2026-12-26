from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_client as ui


class RoomClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ui.report()

    def test_help_topics_and_volume_controls(self):
        self.assertEqual(self.data["clients"], 2)
        self.assertEqual(self.data["help_counts"], [29, 52, 424, 0, 0])
        self.assertEqual([t[:3] for t in self.data["help_sections"]],
                         [(3, 0, 5), (3, 3, 5), (9, 0, 3), (9, 3, 5),
                          (9, 5, 7), (10, 17, 19), (11, 22, 26)])
        self.assertEqual(self.data["chat_volume"], [3, [2, 3, 4, 5, 5], [1, 1, 2, 3, 4]])

    def test_right_down_double_and_release_are_distinct(self):
        rows = self.data["buttons"]
        self.assertEqual([m for m, *_, enters in rows if enters], [0x204, 0x206])
        self.assertEqual([r[2] for r in rows], [1, 4, 17, 2, 8, 34])
        self.assertEqual(rows[4], [0x205, 0, 8, 0, 0, False])
        self.assertEqual(self.data["guard_stops"], [True]*5)
        self.assertFalse(any(self.data["limits"].values()))
        for boundary in (0x42a219, 0x42a265, 0x42f76c, 0x439443, 0x4394b3):
            self.assertFalse(any(a <= boundary < b for a, b in ui.RANGES))

    def test_centered_pixels_and_directions(self):
        self.assertEqual(self.data["origin"], [320, 240])
        expected = [(288, 216), (320, 192), (352, 216), (384, 240),
                    (352, 264), (320, 288), (288, 264), (256, 240)]
        self.assertEqual(len(self.data["controls"]), 16)
        for d, n, pixel, goal, heading in self.data["controls"]:
            self.assertEqual(pixel, [a+n*(b-a) for a, b in zip([320, 240], expected[d], strict=True)])
            self.assertEqual(heading, (d+3) % 8)
            dx, dy = ui.queue.VECTORS[heading]
            self.assertEqual(goal, [16+n*dx, 20+n*dy])

    def test_mouse_heading_and_final_step_are_separate(self):
        poses = self.data["poses"]
        self.assertEqual(self.data["comparison_trials_per_client"], 264)
        self.assertEqual((len(poses), sum(r[5] for r in poses)), (17, 10))
        self.assertEqual(poses[2], [3014, 2, [15, 16], 6, 1, False, [288, 264], [14, 16], 1])
        self.assertEqual(poses[4], [3014, 4, [15, 16], 2, 1, False, [352, 216], [16, 16], 5])
        self.assertEqual(poses[14], [4014, 6, [18, 16], 2, 1, True, [352, 216], [19, 16], 5])
        for floor, _, _, d, _, _, _, goal, heading in poses:
            self.assertEqual(heading, (d+3) % 8)
            self.assertIn(goal, {3014: [[14, 16], [16, 16]], 4014: [[17, 19], [19, 16]]}[floor])

    def test_bad_heading_bad_source_and_changed_help_fail(self):
        for d, distance in ((-1, 1), (8, 1), (False, 1), (0, 0), (2, 3)):
            with self.subTest(direction=d, distance=distance), self.assertRaises(ValueError):
                ui._aim(None, [16, 20], d, distance)
        with patch.object(ui, "HELP", ui.HELP[:-1]), self.assertRaises(ValueError):
            ui.report()
        with TemporaryDirectory() as root, self.assertRaises(ValueError):
            ui.report(root)

    def test_repeat_both_clients_and_reject_changed_volume(self):
        baseline = ui._collect()
        other = deepcopy(baseline)
        other["chat_volume"][0] = 5
        with patch.object(ui.client, "_image", return_value=b"fixture") as image, \
             patch.object(ui, "_collect", side_effect=[baseline, baseline, other]), self.assertRaises(ValueError):
            ui.report("unused")
        self.assertEqual(image.call_count, 2)


if __name__ == "__main__":
    unittest.main()
