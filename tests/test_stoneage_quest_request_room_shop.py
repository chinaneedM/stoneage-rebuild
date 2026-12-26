from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_shop as shop


class RoomShopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = shop.report()
        cls.rows = cls.data["rows"]

    def test_only_the_selected_shop_blocks_are_generated(self):
        self.assertEqual(self.data["source_rows_per_trial"], 1)
        self.assertEqual(self.data["registrations"], 2)
        self.assertEqual([r["index"] for r in self.rows], [16, 23])
        self.assertEqual([r["pose"] for r in self.rows], [[3014, 18, 18, 6], [4014, 13, 16, 4]])
        self.assertEqual([r["planes"] for r in self.rows], [[5019, 0], [5015, 0]])

    def test_no_trade_and_no_dialogue(self):
        self.assertEqual([self.data[k] for k in ("template", "role", "actor_type")], [9, 20, 25])
        for row in self.rows:
            self.assertEqual((row["actor"], row["object"]), (1, 0))
            self.assertEqual(row["work"], [0]*7)
            self.assertEqual(row["bound"], [0, 8, 15])
        native = shop._Shop.native_functions
        self.assertEqual({name for name in native if "ItemShop" in name}, {shop.SLOTS[0]})
        self.assertFalse({shop.SLOTS[8], shop.SLOTS[15], shop.room.listener.CONNECTION,
                          shop.room.listener.SLOTS[0]} & native)
        self.assertFalse(any(self.data["limits"].values()))

    def test_other_role_or_changed_site_rejected(self):
        with patch.dict(shop.SLOTS, {8: shop.room.listener.SLOTS[8]}), self.assertRaises(ValueError):
            shop.report()
        for field, index in (("pose", 1), ("work", 2), ("bound", 1), ("planes", 0)):
            rows = deepcopy(self.rows)
            rows[0][field][index] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                shop._check(rows)

    def test_missing_input_yields_no_snapshots(self):
        seen = {}
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            shop._measure(td, observe=seen.__setitem__)
        self.assertFalse(seen)
