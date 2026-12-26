from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_ticket_wallet as wallet


class TicketWallet(unittest.TestCase):
    def test_two_prices_on_four_separate_drafts(self):
        r = wallet.report()
        self.assertFalse(any(r["limits"].values()))
        self.assertEqual((r["field79"], r["original_drafts"], r["balance_controls"]), (0, 8, 10))
        self.assertEqual(r["rows"][:8], [[b, 1000000, p, 1, a] for b in range(1, 5)
                                        for p, a in ((200, 999800), (400, 999600))])

    def test_equal_price_and_one_below(self):
        rows = {(b, p): (rc, a) for _, b, p, rc, a in wallet.report()["rows"][8:]}
        self.assertEqual(len(rows), 10)
        for price in (200, 400):
            self.assertEqual(rows[99, price], (0, 99))
            self.assertEqual(rows[price-1, price], (0, price-1))
            self.assertEqual(rows[price, price], (1, 0))
        self.assertEqual(rows[400, 200], (1, 200))

    def test_reject_incomplete_or_wrong_debit(self):
        rows = wallet.report()["rows"]
        with self.assertRaises(ValueError):
            wallet._check(rows[:-1])
        for col, value in enumerate((True, 99, 400, True, 1000000)):
            bad = deepcopy(rows)
            bad[0][col] = value
            with self.subTest(column=col), self.assertRaises(ValueError):
                wallet._check(bad)

    def test_pin_before_read(self):
        with TemporaryDirectory() as directory:
            (Path(directory)/"gmsv.exe").write_bytes(b"unmatched")
            with self.assertRaisesRegex(ValueError, "identity"):
                wallet.report(directory)
