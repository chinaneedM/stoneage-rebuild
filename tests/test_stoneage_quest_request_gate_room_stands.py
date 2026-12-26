from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_room_stands as stands


def _end(start, moves):
    x, y = start
    for d in moves:
        dx, dy = stands.DIRECTIONS[d]
        x, y = x+dx, y+dy
    return [x, y]


class RoomStandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = stands.report()
        cls.rooms = cls.data["rooms"]

    def test_landing_and_owners(self):
        self.assertEqual([[r["entry"], r["floor"], r["landing"], r["issuer"], r["issue_item"], r["shared"]]
                          for r in self.rooms], [
            [4270, 3014, [16, 21], [14, 16], 2624, [16, 16]],
            [4309, 4014, [16, 21], [17, 19], 2625, [19, 16]]])
        self.assertEqual(self.data["shared_roles"], ["transfer", "courier_receiver"])
        self.assertEqual([(r["region"], len(r["issuer_poses"]), len(r["shared_poses"])) for r in self.rooms],
                         [(13, 4, 4), (27, 6, 3)])

    def test_orientation_and_replayed_arrival_paths(self):
        self.assertEqual(self.data["facing_trials"], 768)
        for room in self.rooms:
            for role in self.data["role_order"]:
                for xy, look, distance, moves, steps, doors in room[role+"_poses"]:
                    self.assertEqual(_end(room["landing"], moves), xy)
                    self.assertEqual(_end(xy, [look]*distance), room[role])
                    self.assertEqual(moves[0], 0)
                    self.assertLessEqual(len(moves), steps)
                    self.assertEqual(len(doors), 2)
                    self.assertGreater(min(doors), 0)
        self.assertEqual([r["nearest_steps"] for r in self.rooms], [[3, 3], [1, 5]])
        self.assertEqual([r["adjacent_only_steps"] for r in self.rooms], [[4, 4], [1, 5]])

    def test_stationary_turn_and_timed_stand(self):
        a, b = self.rooms
        self.assertEqual(a["common"], [[[15, 16], 6, 2], [[15, 17], 7, 1]])
        self.assertEqual(b["common"], [])
        self.assertEqual([(r["minimum_gap"], r["minimum_relocation"], r["from_timed_pose"]) for r in self.rooms],
                         [(0, 1, 1), (2, 2, 2)])
        self.assertEqual([r["timed_pose"] for r in self.rooms], [[[16, 17], 0], [[18, 16], 2]])

    def test_all_pose_pairs_and_single_relocation(self):
        for room, expected in zip(self.rooms, ((4, 4), (5, 7)), strict=True):
            for a, row in zip(room["issuer_poses"], room["issuer_to_shared_moves"], strict=True):
                for b, moves in zip(room["shared_poses"], row, strict=True):
                    self.assertEqual(_end(a[0], moves), b[0])
            for role, total in zip(self.data["role_order"], expected, strict=True):
                change = room[role+"_first"]
                self.assertEqual(_end(change["first"], change["moves"]), change["second"])
                self.assertEqual(change["gap"], len(change["moves"]))
                self.assertGreater(change["gap"], 0)
                self.assertEqual(change["total"], total)
                first, = [s for s in room[role+"_poses"] if s[0] == change["first"]]
                self.assertEqual(len(first[3])+change["gap"], total)

    def test_one_strict_door_match_and_two_excluded_diagonals(self):
        a, b = self.rooms
        self.assertEqual(a["door_pose_matches"], [])
        self.assertEqual(b["door_pose_matches"], [
            ["issuer", [16, 20], 1, 4310, 4, [1], None, True],
            ["issuer", [16, 20], 1, 4311, 5, [1, 1, 1], 4310, False],
            ["issuer", [17, 20], 0, 4310, 5, [1, 1, 0], None, False]])

    def test_blocked_flank_prevents_shortcut(self):
        class Grid:
            def free(self, xy):
                return xy in {(1, 0), (1, 1), (2, 1)}

        self.assertEqual(stands._paths(Grid(), (0, 0)), {
            (0, 0): [], (1, 0): [2], (1, 1): [2, 4], (2, 1): [2, 4, 2]})

    def test_no_live_claims_or_selection(self):
        self.assertFalse(any(self.data["limits"].values()))
        self.assertIsNone(self.data["selected"])

    def test_changed_poses_paths_door_lengths_or_inputs_rejected(self):
        for i, j, k, value in ((0, 0, 1, 7), (0, 1, 3, [0, 7]), (1, 0, 5, [1, 3]), (2, 0, 0, [1])):
            samples = deepcopy(stands.SAMPLES)
            samples[3014][i][j][k] = value
            with self.subTest(field=(i, j, k)), self.assertRaises(ValueError):
                stands._check(samples)
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            stands.report(td)
        with patch.object(stands, "DIRECTIONS", stands.DIRECTIONS[::-1]), self.assertRaises(ValueError):
            stands.report()
