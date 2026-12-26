import unittest
from copy import deepcopy
from unittest.mock import patch

from tools import stoneage_quest_request_ticket_service as service


class TicketServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = service.report()

    def test_distinct_buy_and_sell_inputs(self):
        doc = self.data
        self.assertEqual(doc["counters"], [[4000, 99, 85], [1100, 86, 107]])
        self.assertEqual((doc["item"], doc["buy_list_rate"], doc["buy_display"]), (2422, 1.0, 200))
        self.assertEqual(doc["sell_list_rate"], 0.5)
        self.assertEqual(doc["sales"], [[2422, 0, 100, 100], [2423, 1, 5, -1], [2427, 1, 0, -1]])
        self.assertEqual(service.TABLE[2422][0::2], service.TABLE[2423][0::2])
        self.assertEqual([row[-1] for row in doc["ordinary_buy"]], ["unknown_argument_grammar"] * 2)
        self.assertFalse(any(doc["limits"].values()))

    def test_capacity_and_balance_are_separate_conditions(self):
        checks = {tuple(x[:4]): x[4:] for x in self.data["checks"]}
        self.assertEqual(len(checks), 11)
        for gold, reached in ((99, False), (199, False), (200, True)):
            self.assertEqual(checks[1, 1, 1, gold], [1, 200, reached])
        self.assertEqual(checks[1, 1, 7, 1000000], [1, 200, True])
        for key in ((1, 1, 15, 1000000), (0, 1, 1, 200), (2, 1, 1, 200), (1, 0, 1, 200)):
            self.assertEqual(checks[key], [None, None, False])
        self.assertEqual(checks[1, 2, 14, 200], [1, 200, True])
        self.assertEqual(checks[1, 2, 13, 399], [2, 400, False])
        self.assertEqual(checks[1, 2, 13, 400], [2, 400, True])

    def test_same_image_and_equipment_do_not_trigger_free_path(self):
        doc = self.data
        self.assertEqual(doc["gate_sources"], [[10202, 22, 28], [10202, 22, 32]])
        self.assertEqual((doc["window"], doc["per_gate"]), (271, 25))
        self.assertEqual(doc["free_slots"], list(range(5, 20)))
        self.assertEqual(doc["controls"], [["empty", 0, 1], ["reward", 0, 1], ["same_graphic", 0, 1],
                                           ["six_reward", 0, 1], ["six_reward_ticket", 1, 12]])
        _, gates, _ = service._reference()
        for gate in gates:
            for label, passed, buttons, visited in gate:
                if label.startswith("slot_"):
                    slot = int(label[5:])
                    self.assertEqual((passed, buttons), (1, 12) if slot >= 5 else (0, 1))
                    self.assertEqual(visited, list(range(5, slot+1 if slot >= 5 else 20)))

    def test_independent_replies_stop_before_movement(self):
        for cases, y in zip(self.data["replies"], [33, 27], strict=True):
            self.assertEqual(cases[:3], [["reward", 1, 1, 0, 0, None], ["slot_5", 8, 1, 0, 0, None],
                                         ["slot_5", 4, 3, 0, 0, None]])
            self.assertEqual([row[4] for row in cases[3:]], [1, 15, 8])
            self.assertTrue(all(row[1] == 4 and row[-1] == [10202, 21, y] for row in cases[3:]))
        self.assertFalse(self.data["limits"]["debit_requested"])
        self.assertFalse(self.data["limits"]["movement"])
        self.assertFalse(self.data["limits"]["ticket_consumption_verified"])

    def test_no_fallback_for_missing_source_or_one_changed_site(self):
        with patch.object(service, "checked", side_effect=ValueError("absent")), self.assertRaisesRegex(
                ValueError, "absent"):
            service.report(".")
        observations = service._reference()
        # The compact report only summarizes one counter and one gate. The
        # other two must independently agree before the summary can be used.
        for index in (0, 1, 2):
            changed = deepcopy(observations)
            changed[index][1] = deepcopy(changed[index][1])
            if index == 0:
                changed[0][1]["sales"][0][3] = -1
            elif index == 1:
                changed[1][1][-1][2] = 1
            else:
                changed[2][1][-1][-1][2] += 1
            with self.subTest(site=index), patch.object(service, "_measure", return_value=changed), \
                    self.assertRaisesRegex(ValueError, "different service traces"):
                service.report(".")

    def test_metadata_and_fixture_drift(self):
        with patch.dict(service.TABLE, {2422: (24222, 1, 16, 0)}), self.assertRaisesRegex(
                ValueError, "changed service evidence"):
            service.report()
        with patch.object(service, "CASES", service.CASES[1:]), self.assertRaisesRegex(
                ValueError, "different service traces"):
            service.report()


if __name__ == "__main__":
    unittest.main()
