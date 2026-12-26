from collections import Counter
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_heading as heading


class RoomHeadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = heading.report()
        cls.rooms = cls.data["rooms"]

    def test_every_step_converts_the_displacement_and_avoids_exit_events(self):
        self.assertEqual(self.data["clients"], 2)
        self.assertEqual(self.data["client_heading_by_room_heading"], [3, 4, 5, 6, 7, 0, 1, 2])
        headings = Counter()
        for room in self.rooms:
            poses = {i: xy for i, xy, *_ in room["rays"]}
            for i, j, steps in room["paths"]:
                x, y = room["landing"] if i is None else poses[i]
                for d, client_d, u, v, code, proposal in steps:
                    headings[d] += 1
                    self.assertEqual((u-x, v-y), heading.approach.directions[d])
                    self.assertEqual((u-x, v-y), heading.queue.VECTORS[client_d])
                    self.assertEqual((code, proposal), (0, [0]*4))
                    x, y = u, v
                self.assertEqual([x, y], poses[j])
        self.assertEqual([headings[i] for i in range(8)], [41, 10, 10, 8, 6, 15, 5, 12])
        totals = self.data["counts_per_client"]
        self.assertEqual([totals[k] for k in ("initial_paths", "initial_steps", "following_paths",
                                             "following_steps", "path_events")], [10, 41, 24, 66, 0])

    def test_adjacent_and_two_tile_sightlines_keep_the_arrival_heading(self):
        lengths = Counter()
        targets = {3014: {(3,): [14, 16], (1, 2): [16, 16]}, 4014: {(3,): [17, 19], (1, 2): [19, 16]}}
        for room in self.rooms:
            for i, xy, labels, front, ray in room["rays"]:
                lengths[len(ray)] += 1
                self.assertEqual(front, [labels] if len(ray) == 1 else [])
                self.assertEqual(ray[-1][2:4], targets[room["floor"]][tuple(labels)])
                for _, j, path in room["paths"]:
                    if j == i:
                        self.assertTrue(all(s[:2] == path[-1][:2] for s in ray))
                self.assertTrue(all(s[4:] == [0, [0]*4] for s in ray))
        self.assertEqual(lengths, {1: 7, 2: 3})
        self.assertEqual(self.data["counts_per_client"]["ray_steps"], 13)

    def test_ten_reverse_controls_revisit_two_distinct_landings(self):
        distinct = set()
        for room in self.rooms:
            first = {j: path[0] for i, j, path in room["paths"] if i is None}
            for j, start, step in room["returns"]:
                distinct.add((room["floor"], tuple(start), tuple(step[2:4])))
                self.assertEqual(start, first[j][2:4])
                self.assertEqual(step[:2], [(n+4) % 8 for n in first[j][:2]])
                self.assertEqual(step[2:4], room["landing"])
                self.assertEqual(step[4:], [3, [1, 1, 1, 0]])
        self.assertEqual(len(distinct), 2)
        self.assertEqual(self.data["counts_per_client"]["reverse_events"], 10)
        self.assertFalse(any(self.data["limits"].values()))

    def test_changed_direction_or_result_rejected(self):
        for i in range(5):
            rows = deepcopy(self.rooms)
            rows[0]["paths"][0][2][0][i] += 1
            with self.subTest(i=i), self.assertRaises(ValueError):
                heading._check(rows)
        rows = deepcopy(self.rooms)
        rows[-1]["returns"][-1][-1][-1][0] = 0
        with self.assertRaises(ValueError):
            heading._check(rows)
        with patch.object(heading.queue, "VECTORS", heading.queue.VECTORS[::-1]), self.assertRaises(ValueError):
            heading.report()

    def test_missing_client_inputs_rejected(self):
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            heading.report(td)
