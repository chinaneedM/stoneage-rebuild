from types import SimpleNamespace
import unittest

from tools import stoneage_quest_station_fixed_fees as audit
from tools.stoneage_quest_exchange_remaining_probe import RemainingProbe


class FixedFees(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sites = audit.targets()

    def test_original_offer_and_number(self):
        a, b = self.sites[111], self.sites[321]
        self.assertEqual((a["role"], a["item"], a["price"], a["line"]), ("REQUEST",2527,1000,18))
        self.assertEqual((b["role"], b["item"], b["price"], b["line"]), ("ACCEPT",18560,50,13))
        self.assertEqual(a["before"], [[], [], [27], 1, 20])
        self.assertEqual(b["before"], [[], [], [], 1, 20])
        self.assertNotEqual(a["section"], b["section"])

    def test_separate_inputs_and_unchanged_default_scope(self):
        self.assertEqual(RemainingProbe.display_numbers, (33,36,1149))
        for ref in self.sites.values():
            fee = ref["price"]
            rows = list(audit.cases(fee))
            self.assertEqual([x[1] for x in rows], [99, fee-1, fee, fee+1, fee, fee, fee])
            self.assertEqual(rows[4:], [("decline",fee,8,None), ("factory",fee,4,"factory"),
                                        ("insert",fee,4,"insert")])

    def test_premature_debit_and_zero_write(self):
        def check(header, option, final):
            row = dict(stop="return", writes=[final], prices=[50])
            def step(*args):
                probe.gold = final
                return row, {}, {}
            probe = SimpleNamespace(gold=50, price=50, decision=([0,1,430],1), ops=[],
                                    step=step, state=lambda bag:[])
            return audit.FeeCheck.stage(probe, None, {}, {}, header, option)
        with self.assertRaisesRegex(ValueError, "unconfirmed debit"):
            check([0,12,235],4,0)
        with self.assertRaisesRegex(ValueError, "wrong debit"):
            check([0,1,430],1,1)
        self.assertEqual(check([0,1,430],1,0)[0]["balance"], 0)
