from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_issuer as issuer


class RoomIssuerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = issuer.report()
        cls.rows = cls.data["rows"]

    def test_independent_sites_planes_and_source_blocks(self):
        self.assertEqual(self.data["source_rows_per_trial"], 1)
        self.assertEqual(self.data["registrations"], 2)
        self.assertEqual([r["index"] for r in self.rows], [19, 25])
        self.assertEqual([r["pose"] for r in self.rows], [[3014, 14, 16, 4], [4014, 17, 19, 6]])
        self.assertEqual([r["planes"] for r in self.rows], [[5005, 0], [5015, 0]])

    def test_actor_object_join_and_original_slots(self):
        self.assertEqual(self.data["work_indices"], [0, 70, 86, 88, 98, 99, 100])
        for row in self.rows:
            self.assertEqual((row["actor"], row["object"]), (1, 0))
            self.assertEqual(row["work"], [0, row["object"], 1, 0, 0, 0, 0])
            self.assertEqual(row["bound"], [0, 5, 6, 8, 15])
        room = issuer.room
        self.assertTrue({room.DEFAULT, room.INIT, room.ACTIVATE, room.listener.SLOTS[0],
                         room.overlap.APPEND} <= issuer._Issuer.native_functions)
        self.assertFalse({room.listener.CONNECTION, room.listener.WINDOW, room.listener.SLOTS[8],
                          room.listener.SLOTS[15]} & issuer._Issuer.native_functions)
        self.assertFalse(any(self.data["limits"].values()))

    def test_wrong_floor_direction_plane_role_or_slot_rejected(self):
        for field, i in (("pose", 0), ("pose", 3), ("planes", 0), ("work", 2), ("bound", 3)):
            rows = deepcopy(self.rows)
            rows[1][field][i] += 1
            with self.subTest(field=field, index=i), self.assertRaises(ValueError):
                issuer._check(rows)
        with patch.object(issuer, "SITES", issuer.SITES[::-1]), self.assertRaises(ValueError):
            issuer.report()

    def test_missing_private_input_cannot_produce_snapshot(self):
        seen = {}
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            issuer._measure(td, observe=seen.__setitem__)
        self.assertFalse(seen)
