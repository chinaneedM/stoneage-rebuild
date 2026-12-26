from copy import deepcopy
import unittest

from tools import stoneage_quest_request_ticket_joint as joint


class TicketJoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = joint.report()
        cls.rows = {tuple(r["case"]): r for r in cls.report["rows"]}

    def test_full_and_short_cases_independent_of_numeric_tax_fixture(self):
        self.assertEqual(len(self.rows), 16)
        self.assertFalse(any(self.report["limits"].values()))
        for i in (3, 4):
            for tax in (0, 1):
                for n in (1, 2):
                    r = self.rows[i, tax, n, 24]
                    self.assertEqual((r["result"], r["debit"], r["status"], r["gold"]),
                                     (1, [1], 1, 1000000-200*n))
                    self.assertEqual(r["tax_input"], 80*n)
                    self.assertEqual(r["added"], [[12+j, 9+j, 2422] for j in range(n)])

    def test_second_failure_leaves_one_unpaid_item_in_the_disposable_draft(self):
        for i in (3, 4):
            for tax in (0, 1):
                first, second = self.rows[i, tax, 1, 8], self.rows[i, tax, 2, 9]
                for r in (first, second):
                    self.assertEqual((r["result"], r["gold"], r["debit"], r["status"]), (0, 1000000, [], 0))
                self.assertEqual((first["created"], first["added"]), ([-1], []))
                self.assertEqual((second["created"], second["added"]), ([1, -1], [[12, 1, 2422]]))

    def test_drift_in_independent_inputs(self):
        base = (joint._expected(), joint.shop.report()["trials"], joint.wallet.report()["rows"],
                joint.items.report()["rows"])
        for i in range(4):
            rows, trials, balances, inv = deepcopy(base)
            if i == 0:
                rows[0]["gold"] = 1000000
            elif i == 1:
                trials[:] = [t for t in trials if t["occupied"] != 7]
            elif i == 2:
                balances.remove([3, 1000000, 200, 1, 999800])
            else:
                inv[0]["reads"][0][1].pop()
            with self.subTest(i=i), self.assertRaises(ValueError):
                joint._check(rows, trials, balances, inv)
