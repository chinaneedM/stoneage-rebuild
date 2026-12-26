import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_handoff as handoff


class HandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = handoff.report()
        cls.rooms = {r["floor"]: r for r in cls.doc["rooms"]}
        cls.matches = {(b, f, name): passed for b, f, name, *passed in cls.doc["matches"]}

    def test_two_listeners_and_a_different_issuer(self):
        self.assertEqual(self.doc["label_order"], ["transfer", "courier_receiver"])
        self.assertEqual(self.rooms[3014]["site"], [3014, 16, 16])
        self.assertEqual(self.rooms[4014]["site"], [4014, 19, 16])
        self.assertEqual(self.rooms[3014]["issuer"], [3014, 14, 16])
        self.assertEqual(self.rooms[4014]["issuer"], [4014, 17, 19])
        for f, room in self.rooms.items():
            self.assertNotEqual(room["issuer"], room["site"])
            self.assertTrue(room["held_overlap"])
            self.assertEqual(room["separate_reference_floor"], f-3)
            self.assertEqual(room["listener_stops"],
                             [(1, "before_window_selection"), (2, "before_connection_lookup")])
            self.assertEqual(len(set(room["argument_sha256"])), 3)
        self.assertEqual(self.rooms[3014]["argument_sha256"][0], self.rooms[4014]["argument_sha256"][0])
        self.assertNotEqual(self.rooms[3014]["argument_sha256"][1], self.rooms[4014]["argument_sha256"][1])

    def test_inventory_and_birth_comparisons_are_independent(self):
        self.assertEqual((self.doc["fields_read"], self.doc["field_values"]), ([8, 79], [1, 0]))
        self.assertTrue(self.doc["empty_pet_fixture"])
        self.assertEqual((len(self.matches), self.doc["conditions_tested"]), (36, 576))
        for birth in (3, 4):
            for floor in (3014, 4014):
                for name in handoff.CASES[:7]:
                    self.assertEqual(self.matches[birth, floor, name][:2], [[1], [1]])
                for name in handoff.CASES:
                    self.assertEqual(self.matches[3, floor, name], self.matches[4, floor, name])

    def test_cross_room_delivery_literals_match_only_opposite_control(self):
        self.assertEqual(self.doc["courier_item_levels"], [[1, 9], [10, 19]])
        self.assertEqual(self.doc["courier_pet_levels"], [20, 29])
        self.assertFalse(self.doc["pet_delete_literal"])
        self.assertEqual(self.rooms[3014]["delivery_items"], [2625, 4212])
        self.assertEqual(self.rooms[4014]["delivery_items"], [2624, 12874])
        for f, other in ((3014, 4014), (4014, 3014)):
            item = self.rooms[f]["issue_item"]
            self.assertEqual(item, self.rooms[other]["delivery_items"][0])
            for birth in (3, 4):
                key = f"courier_{item}"
                self.assertEqual(self.matches[birth, other, key][1], [4])
                self.assertNotIn(4, self.matches[birth, f, key][1])

    def test_multiple_matching_issuer_conditions_remain_unselected(self):
        self.assertEqual(self.matches[3, 3014, "empty"][2], [1])
        self.assertEqual(self.matches[4, 4014, "empty"][2], [1, 4])
        self.assertEqual(self.matches[4, 4014, "ticket_stop"][2], [1, 4])
        self.assertEqual(self.matches[4, 4014, "courier_2625"][2], [])
        self.assertIsNone(self.doc["selected"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_numbered_deliveries_and_transfer_reference(self):
        self.assertEqual(self.doc["task1"], dict(pickup=[20105, 16, 20], delivery=[3110, 16, 15],
                                                item=2401, reward=2427))
        third, fourth = self.doc["drafts"]
        self.assertEqual([(r["birth"], r["field30"], r["task2_sites"], r["issued"], r["returned"])
                          for r in (third, fourth)], [(3, 4, [21, 22], 2414, 2415), (4, 8, [22, 21], 2415, 2414)])
        self.assertEqual(third["contacts"], [[2000, 55, 92], [1000, 57, 124]])
        self.assertEqual(fourth["contacts"], third["contacts"][::-1])
        for row in (third, fourth):
            self.assertEqual(row["request_headers"], [[12, 234], [1, 231]])
            self.assertEqual(row["delivery_headers"], [[12, 235], [1, 430]])
            self.assertEqual(row["detached_start"], [2000, 65, 58])
            self.assertNotIn(self.doc["transfer_target"], row["contacts"])

    def test_ticket_controls_are_separate(self):
        self.assertEqual(self.doc["ticket_slots"][-2:], [[11, 2427], [12, 2422]])
        for row in self.doc["drafts"]:
            self.assertEqual(row["ticket_requests"], [[10202, 21, 33], [10202, 21, 27]])
            self.assertNotIn(self.doc["transfer_target"], row["ticket_requests"])
            self.assertNotIn(2422, (row["issued"], row["returned"]))

    def test_reject_incomplete_or_collapsed_receipts(self):
        data = handoff._expected()
        with self.assertRaises(ValueError):
            handoff._check("wrong", data)
        with self.assertRaises(ValueError):
            handoff._check(handoff.TRACE, data[:-1])
        row = next(v for v in data if v[:3] == [4, 4014, "empty"])
        row[-1] = [1]
        with self.assertRaises(ValueError):
            handoff._check(handoff.TRACE, data)

    def test_reject_unchecked_input(self):
        with patch.object(handoff, "CASES", handoff.CASES[::-1]), self.assertRaises(ValueError):
            handoff.report()


if __name__ == "__main__":
    unittest.main()
