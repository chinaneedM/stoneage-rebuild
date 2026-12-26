from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_ticket_inventory as ticket


class TicketInventoryTests(unittest.TestCase):
    def test_independent_requests_and_readback(self):
        data = ticket.report()
        self.assertFalse(any(data["limits"].values()))
        self.assertEqual(data["reader_return"], 1)
        self.assertEqual(data["item_change"], [59, 1, 0])
        slots = [[k, item] for k, item in enumerate((*ticket.task.PRESENT, 2427, 2422), 5)]
        for birth, row in enumerate(data["rows"][:2], 3):
            self.assertEqual(row["birth"], birth)
            self.assertEqual(row["extra"], [[2427, 8, 11], [2422, 9, 12]])
            self.assertEqual([[s, n] for s, _, n in row["bag"]], slots)
            self.assertEqual(row["reads"], [["original", slots], ["no_last_item", slots[:-1]]])

    def test_registration_failure_and_slot_failure_differ(self):
        short, full = ticket.report()["rows"][2:]
        self.assertEqual(short["extra"], [[2427, 1, 11], [2422, -1, None]])
        self.assertEqual(full["extra"], [[2427, 8, 11], [2422, 9, 20]])
        for row in (short, full):
            self.assertEqual([n for _, _, n in row["bag"]], [*ticket.task.PRESENT, 2427])
            self.assertEqual(row["reads"], [])

    def test_no_false_recovery_or_unverified_insertion(self):
        for case, key, new in ((0, "reads", ["no_last_item", [[12, 2422]]]),
                               (1, "bag", [12, 9, 2423]), (2, "extra", [2422, -1, 12]),
                               (3, "extra", [2422, 9, 12])):
            with self.subTest(case=case), self.assertRaises(ValueError):
                rows = ticket._expected()
                rows[case][key][-1] = new
                ticket._check(rows)

    def test_reject_missing_private_inputs(self):
        with TemporaryDirectory() as root, self.assertRaises(ValueError):
            ticket.report(root)
