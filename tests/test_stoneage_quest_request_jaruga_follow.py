from copy import deepcopy
import unittest

from tools import stoneage_quest_request_jaruga_follow as follow


class JarugaFollowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = follow.load_report()
        cls.rows = cls.data["observations"]
        cls.prior = follow.origin.load_report()["observations"]

    def test_scoped_callbacks_only(self):
        self.assertEqual(self.data["sources"]["base_blob"], follow.origin.BLOB)
        self.assertEqual([s[:4] for s in self.data["sources"]["sites"]],
                         [[1, 20508, 12, 11], [5, 3000, 114, 69]])
        self.assertEqual((len(self.rows), sum(map(len, self.rows.values()))), (10, 24))
        self.assertEqual(self.data["balance"], 99)
        self.assertFalse(any(self.data["limits"].values()))

    def test_completed_19_and_retained_2465_take_priority(self):
        message = self.rows["carried"][0]
        self.assertEqual(message["post"], self.prior["route"][-1]["post"])
        self.assertEqual(message["selected"], [[3, 1], None])
        self.assertFalse(message["changes"])
        for key in ("carried", "direct", "zero", "last_slot", "full", "wood_only"):
            self.assertFalse(any(2485 in r["requested"] for r in self.rows[key]))

    def test_return_of_2478_reopens_request_without_spending_2467(self):
        self.assertEqual(self.rows["carried"][1:], self.rows["direct"])
        self.assertEqual(self.rows["direct"], self.rows["zero"])
        for key, slot in (("carried", 8), ("last_slot", 19)):
            before, first, second, again = self.rows[key]
            self.assertEqual(first, again)
            self.assertEqual([r["selected"][0][0] for r in (first, second, again)], [16, 15, 16])
            self.assertTrue(all(r["decline"] for r in (first, second, again)))
            self.assertEqual(first["post"][0], before["post"][0] + [[slot, 2478]])
            self.assertEqual(first["post"][1:], [[], [18, 19], 15, 20])
            self.assertEqual((second["cleared"], second["post"]), ([slot], before["post"]))

    def test_last_slot_and_full_start_at_measured_endpoints(self):
        for key, occupied in (("last_slot", "11"), ("full", "12")):
            self.assertEqual(self.rows[key][0]["post"], self.prior["loaded"][occupied][-1]["post"])
        before, one, two = self.rows["full"]
        self.assertEqual(one, two)
        self.assertEqual(one["selected"][0], [16, 1])
        self.assertEqual((one["requested"], one["changes"], one["post"]), ([], [], before["post"]))
        wood, = self.rows["wood_only"]
        self.assertEqual((wood["selected"], wood["changes"]), ([[0, 1], None], []))

    def test_2485_requires_independent_inputs_and_never_proves_movement(self):
        first, again = self.rows["without_2465"]
        self.assertEqual(again["post"][0], [[5, 2467], [6, 2484], [7, 2485], [8, 2485]])
        for row in (first, again, self.rows["same_slots"][0], self.rows["without_end19"][0]):
            self.assertEqual((row["selected"][0], row["requested"], row["cleared"]), ([5, 1], [2485], []))
        self.assertEqual(self.rows["same_slots"][0]["post"][0][0], [5, 2479])
        self.assertEqual(self.rows["without_end19"][0]["post"][2], [18])
        last, full = self.rows["altered_capacity"]
        self.assertEqual(last["inserted"], [19])
        self.assertEqual((full["post"], full["changes"]), (last["post"], []))

    def test_no_relabeling_interference_or_fabricated_debits(self):
        for key, index, field, value in (("carried", 0, "selected", [[5, 1], None]),
                                         ("direct", 0, "cleared", [6]),
                                         ("last_slot", 2, "cleared", [8]),
                                         ("full", 2, "inserted", [19])):
            altered = deepcopy(self.data)
            altered["observations"][key][index][field] = value
            with self.assertRaises(ValueError):
                follow.verify(altered)
        for key in ("item_2485_from_normal_endpoint", "wood_payment", "player_write"):
            altered = deepcopy(self.data)
            altered["limits"][key] = True
            with self.assertRaises(ValueError):
                follow.verify(altered)


if __name__ == "__main__":
    unittest.main()
