from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_ticket_charge as charge


class TicketChargeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = charge.report()
        cls.cases = {tuple(row[:5]): row[5:] for row in cls.doc["rows"]}

    def test_sites_and_stops(self):
        self.assertEqual(self.doc["sites"], [[4000, 99, 85], [1100, 86, 107]])
        self.assertEqual(len(self.cases), 32)
        self.assertEqual(self.doc["stops"], {"before_connection_lookup": 5, "before_factory": 15, "return": 12})
        self.assertEqual((self.doc["item"], self.doc["unit_price"]), (2422, 200))

    def test_projected_4000_stops_before_tax_return_for_both_quantities(self):
        reads = [[1, 9], [2, 9], [3, 9], [4, 9], [4, 5], [4, 6], [4, 8]]
        for qty in (1, 2):
            for occupied, gold in ((1, 200*qty), (7, 1000000)):
                self.assertEqual(self.cases[4000, "projected", qty, occupied, gold],
                                 [qty, 200*qty, 80*qty, reads, None, "before_connection_lookup", None])

    def test_1100_never_reads_records_and_empty_4000_reads_four_ninth_fields(self):
        for qty in (1, 2):
            for label in ("projected", "empty"):
                self.assertEqual(self.cases[1100, label, qty, 7, 1000000],
                                 [qty, 200*qty, 80*qty, [], 0, "before_factory", None])
            self.assertEqual(self.cases[4000, "empty", qty, 7, 1000000],
                             [qty, 200*qty, 80*qty, [[i, 9] for i in range(1, 5)], 0, "before_factory", None])

    def test_last_slot_changes_quantity_before_amount_comparison(self):
        for floor in (4000, 1100):
            for label in ("projected", "empty"):
                limited = self.cases[floor, label, 2, 14, 200]
                self.assertEqual(limited, self.cases[floor, label, 1, 1, 200])
                self.assertEqual(limited[:3], [1, 200, 80])

    def test_full_or_insufficient_orders_never_reach_tax(self):
        for floor in (4000, 1100):
            for label in ("projected", "empty"):
                for n, gold in ((1, 99), (2, 399)):
                    self.assertEqual(self.cases[floor, label, n, 1, gold],
                                     [n, n*200, None, [], None, "return", 0])
                self.assertEqual(self.cases[floor, label, 1, 15, 1000000],
                                 [None, None, None, [], None, "return", 0])

    def test_previous_completed_orders_remain_separate(self):
        self.assertEqual(self.doc["static_order"], {
            "before_loop": ["balance", "tax"], "per_item": ["factory", "insert", "notice"],
            "completed_loop": ["debit"], "factory_or_insert_failure_reaches_debit": False})
        self.assertEqual(self.doc["previous_empty_controls"], [
            [f, b, n, list(range(12, 12+n)), 1000000-200*n]
            for f in (4000, 1100) for b in (3, 4) for n in (1, 2)])
        self.assertFalse(any(self.doc["limits"].values()))
        excluded = {"_CONNECT_getFdid", "_getfdFromCharaIndex", charge.FACTORY, charge.INSERT, charge.DEBIT}
        self.assertFalse(excluded & (charge._Order.native_functions | charge._Order.primitives))
        self.assertTrue({charge.SELECT, charge.BUY, charge.TAX} <= charge._Order.native_functions)

    def test_changed_trace_fabricated_return_or_unpaired_roots_rejected(self):
        rows = self.doc["rows"]
        for index, value in ((5, 2), (7, 200), (8, []), (9, 0), (10, "before_factory"), (11, 1)):
            damaged = deepcopy(rows)
            damaged[0][index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                charge._check(damaged, rows)
        with self.assertRaises(ValueError):
            charge._flow([])
        with TemporaryDirectory() as folder:
            for args in ((None, folder), (folder, None), (folder, folder)):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    charge.report(*args)
