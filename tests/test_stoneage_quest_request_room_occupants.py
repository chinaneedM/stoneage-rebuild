from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_occupants as room


class RoomOccupantsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = room.report()
        cls.rows = cls.data["rows"]

    def test_each_record_still_requests_a_draft_with_a_neighbor(self):
        self.assertEqual(len(self.rows), 4)
        self.assertEqual([r["floor"] for r in self.rows], [3014, 4014]*2)
        self.assertEqual([r["indices"] for r in self.rows], [[2, 8], [3, 10], [4, 10], [6, 11]])
        self.assertEqual([r["labels"] for r in self.rows], [[1, 2]]*2 + [[2, 1]]*2)
        for row in self.rows:
            a, b = row["labels"]
            self.assertEqual(row["attempts"], [[0, []], [1, [a]], [0, [b]], [1, [a]], [1, [a]]])
            self.assertEqual(row["states"][0], [2, [1, 1], [[0, 1, a], [1, 2, b]]])

    def test_head_replacement_reuses_character_slot_and_appends_a_new_object(self):
        for row in self.rows:
            a, b = row["labels"]
            states = row["states"]
            self.assertEqual([s[0] for s in states], [2, 2, 1, 1, 2, 2, 2])
            self.assertEqual([s[1] for s in states], [[1, 1], [0, 1], [1, 1], [1, 0],
                                                    [1, 1], [1, 0], [1, 1]])
            self.assertEqual([s[2][0][2] for s in states], [a, b, b, a, a, a, a])
            self.assertEqual(states[2][2], [[1, 2, b], [2, 1, a]])
            self.assertEqual(states[4][2], [[2, 1, a], [3, 2, b]])
            self.assertEqual(states[6][2], [[2, 1, a], [4, 2, b]])

    def test_no_messages_or_connections(self):
        self.assertEqual((self.data["registrations"], self.data["removals"]), (20, 12))
        native = room._Room.native_functions
        self.assertTrue({room.DEFAULT, room.ACTIVATE, room.INIT, room.overlap.APPEND,
                         room.DELETE, room.REMOVE, room.listener.SLOTS[0]} <= native)
        self.assertFalse({room.NOTIFY, room.listener.CONNECTION, room.listener.WINDOW,
                          room.listener.SLOTS[8], room.listener.SLOTS[15]} & native)
        self.assertIsNone(self.data["selected"])
        self.assertFalse(any(self.data["limits"].values()))

    def test_changed_slot_chain_or_input_rejected(self):
        for i in range(3):
            rows = deepcopy(self.rows)
            rows[-1]["states"][2][2][1][i] += 1
            with self.subTest(i=i), self.assertRaises(ValueError):
                room._check(rows)
        rows = deepcopy(self.rows)
        rows[0]["attempts"][1][1].clear()
        with self.assertRaises(ValueError):
            room._check(rows)
        with patch.dict(room.listener.SLOTS, {8: room.listener.SLOTS[15]}), self.assertRaises(ValueError):
            room.report()

    def test_missing_private_input(self):
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            room.report(td)
