from collections import Counter
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_room_approach as room


class RoomApproachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = room.report()
        cls.exits = cls.data["exits"]

    def test_starts_and_reachable_regions(self):
        self.assertEqual([r["start"] for r in self.exits[::2]],
                         [[3006, 21, 16], [3014, 16, 17], [4006, 14, 20], [4014, 18, 16]])
        self.assertEqual([r["component"] for r in self.exits], [121, 121, 13, 13, 113, 113, 27, 27])
        self.assertEqual([r["strict_steps"] for r in self.exits],
                         [[5, 6], [5, 5], [4, 4], [4, 5], [4, 4], [4, 5], [5, 7], [5, 8]])

    def test_each_marker_retains_its_own_room_record(self):
        self.assertEqual([r["ref"] for r in self.exits], [4257, 4258, 4271, 4272, 4303, 4305, 4310, 4311])
        self.assertEqual([r["table_line"] for r in self.exits], [630, 631, 644, 645, 676, 678, 683, 684])
        for a, b in zip(self.exits[::2], self.exits[1::2], strict=True):
            self.assertEqual(a["start"], b["start"])
            self.assertNotEqual(a["source"], b["source"])
            self.assertEqual(a["destination"] == b["destination"], a["ref"] != 4303)
            for current, other in ((a, b), (b, a)):
                diagonal, = [s for s in current["samples"] if s[1] % 2 and s[-1]]
                self.assertEqual(diagonal[4:], [[1, 1, 1], other["ref"], 1])
                self.assertNotEqual(diagonal[0], other["source"][1:])

    def test_all_eight_strict_approaches_finish_on_a_cardinal_step(self):
        earlier = {n: (list(p[1:]), (d+4) % 8) for n, p, d in room.contact.NEIGHBORS}
        for row in self.exits:
            straight, = [s for s in row["samples"] if s[1] % 2 == 0]
            self.assertEqual(straight[4:], [[1], None, 1])
            self.assertEqual([straight[2]+1, straight[3]+1], row["strict_steps"])
            if row["ref"] in earlier:
                self.assertEqual(tuple(straight[:2]), earlier[row["ref"]])
            for stand, direction, *_ in row["samples"]:
                dx, dy = room.home.walk.DIRECTIONS[direction]
                self.assertEqual([stand[0]+dx, stand[1]+dy], row["source"][1:])

    def test_blocked_side_controls_are_distinct_from_side_markers(self):
        self.assertEqual([self.data[k] for k in ("trials", "entered", "entered_beside_other_exit")], [23, 16, 8])
        rejected = [s for r in self.exits for s in r["samples"] if not s[-1]]
        self.assertEqual(Counter(tuple(s[4]) for s in rejected), {(1, 1, 0): 5, (1, 0, 1): 2})
        self.assertTrue(all(s[5] is None and s[1] % 2 for s in rejected))

    def test_local_observation_does_not_allow_an_event_or_transfer(self):
        self.assertFalse(any(self.data["limits"].values()))
        for probe in (room._Last, room._Registry):
            self.assertFalse({room.event.ENTRY, room.reverse.handler.HANDLER, room.reverse.handler.MOVE}
                             & probe.native_functions)

    def test_changed_route_marker_or_terrain_rejected(self):
        for field, value in ((0, 4), (1, 99), (4, 4272), (5, 0), (3, [1, 0, 1])):
            rows = deepcopy(room.SAMPLES)
            rows[4257][3][2][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                room._check(rows)
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            room.report(td)
        with patch.dict(room.PAIRS, {4006: (4305, 4303)}), self.assertRaises(ValueError):
            room.report()
