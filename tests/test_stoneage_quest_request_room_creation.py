import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_creation as probe


class RoomCreationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = probe.report()
        cls.orders = cls.data["orders"]

    def test_complete_loaded_records_remain_in_original_positions(self):
        self.assertEqual([(o["labels"], o["rooms"]) for o in self.orders], [
            ([1, 2], [[3014, 2, 8], [4014, 3, 10]]),
            ([2, 1], [[3014, 4, 10], [4014, 6, 11]])])
        for order in self.orders:
            checks = list(range(12))
            self.assertEqual(order["startup"], [1, 1, checks, True, 0, 12, checks, checks, checks, 0])
            for r in order["pairs"]:
                initial = r["phases"][0]
                self.assertEqual(initial[:2], [1, 0])
                self.assertEqual(initial[4:], [0, 12, checks, [], [], 0])

    def test_periodic_threshold_and_wrap_after_unfulfilled_requests(self):
        for order in self.orders:
            first, due, early, late, next_due = order["periodic"][:5]
            self.assertEqual((first[1], first[4:]), (999999, [12, 12, [], [], [], 0]))
            self.assertEqual(due[4:], [12, 1, [0], [0], [0], 1000000])
            for row in early, late:
                self.assertEqual(row[4:], [1, 1, [], [], [], 1000000])
            self.assertEqual(next_due[4:], [1, 2, [1], [1], [1], 2000000])
            self.assertEqual([r[8][0] for r in order["periodic"] if r[8]], [*range(12), 0])

    def test_per_record_caps_do_not_reserve_a_cell(self):
        for order in self.orders:
            for pair in order["pairs"]:
                a, b = pair["indices"]
                if pair["case"] == "both_free":
                    continue
                skip, ready = (a, b) if pair["case"] == "first_at_cap" else (b, a)
                first, follow = pair["phases"][1:3]
                self.assertEqual(first[2], [ready])
                self.assertEqual(first[6], list(range(ready+1)))
                self.assertEqual(first[7:9], [[ready], [ready]])
                self.assertEqual(follow[2], [a, b])
                self.assertEqual(follow[4], ready+1)
                self.assertEqual(follow[7:9], [[skip], [skip]])

    def test_blocked_tile_counts_for_time_without_a_draft(self):
        for order in self.orders:
            for pair in order["pairs"]:
                if pair["case"] != "both_free":
                    continue
                a, b = pair["indices"]
                blocked, second = pair["phases"][1:3]
                self.assertIs(blocked[3], False)
                self.assertEqual(blocked[7:], [[a], [], 1000000])
                self.assertEqual(second[6:9], [list(range(a+1, b+1)), [b], [b]])

    def test_full_scan_delays_next_attempt_and_late_call_has_one_update(self):
        for order in self.orders:
            for pair in order["pairs"]:
                full, early, next_due, late = pair["phases"][3:]
                self.assertEqual(full[2], [])
                self.assertEqual(sorted(full[6]), list(range(12)))
                self.assertEqual(full[7:], [[], [], 3000000])
                self.assertEqual(early[6:], [[], [], [], 3000000])
                self.assertEqual([next_due[9], late[9]], [4000000, 8000000])
                self.assertEqual(len(late[8]), 1)
                self.assertNotEqual(late[8], next_due[8])

    def test_numeric_observations_never_choose_a_listener(self):
        self.assertFalse(any(self.data["limits"].values()))
        self.assertIsNone(self.data["selected"])
        phases = []
        for order in self.orders:
            phases.extend([order["startup"], *order["periodic"]])
            for pair in order["pairs"]:
                phases.extend(pair["phases"])
        self.assertEqual((len(phases), *[sum(len(r[k]) for r in phases) for k in (6, 7, 8)]),
                         (118, 635, 98, 94))

    def test_bad_pair_order_or_unmeasured_scheduler_rejected(self):
        for pair in ((2, 2), (8, 2), (True, 8), (2, 12), (-1, 0)):
            with self.assertRaises(ValueError):
                probe._schedule(pair, "both_free")
        with self.assertRaises(ValueError):
            probe._schedule((2, 8), "simultaneous_spawn")
        for field, value in ((3, 1), (4, 8), (8, [1]), (9, 1)):
            altered = probe._orders(probe._reference)
            altered[0]["startup"][field] = value
            with patch.object(probe, "_measure", return_value=altered), self.assertRaises(ValueError):
                probe.report("unused")


if __name__ == "__main__":
    unittest.main()
