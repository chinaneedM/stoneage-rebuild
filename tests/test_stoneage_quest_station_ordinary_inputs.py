from collections import Counter
import unittest

from tools import stoneage_quest_station_ordinary_inputs as check


class OrdinaryInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.data = check.targets()

    def test_scope(self):
        rows = [ref for ref, *_ in self.rows.values()]
        self.assertEqual(len({r["script"] for r in rows}), 61)
        self.assertEqual(len({(r["script"], r["ordinal"]) for r in rows}), 103)
        self.assertEqual(Counter(r["category"] for r in rows), dict(prior_exchange=56, other=68))
        self.assertEqual(Counter(tuple(r["header"]) for r in rows),
                         {(0, 12, 235):104, (0, 32, 235):17, (0, 1, 231):3})
        self.assertEqual(sum(not r["before"][0] for r in rows), 50)
        self.assertEqual(sum(len(r["before"][0]) == 1 for r in rows), 35)

    def test_unpriced_scope_and_notices(self):
        self.assertFalse(set(check.EXCLUDED).intersection(self.rows))
        self.assertTrue(all(self.data["scans"][i][3] for i in check.EXCLUDED))
        self.assertFalse(any(r["display"] for r, *_ in self.rows.values()))
        self.assertEqual(self.rows[208][0]["before"], self.rows[211][0]["before"])
        self.assertNotEqual(self.rows[208][0]["script"], self.rows[211][0]["script"])
        self.assertEqual(self.rows[208][2][2], [0, 12, 235])
        self.assertEqual([i for i, (_, _, s, _) in self.rows.items() if s[2][1] == 1], [210, 211, 212])

    def test_keep_flags_and_duplicate_slots(self):
        self.assertEqual(self.rows[220][0]["before"], [[[5, 2744]], [161], [20, 21, 160], 80, 20])
        self.assertNotIn(221, self.rows)
        for i, item in zip((348, 358, 368), (2469, 2470, 2471), strict=True):
            r, _, _, status = self.rows[i]
            self.assertEqual(status, "comparison_only")
            self.assertEqual(r["before"][0], [[s, item] for s in range(5, 19)])
        self.assertEqual([i for i, (r, *_) in self.rows.items() if r["keyword"]], [85, 87, 89, 346])

    def test_no_display_is_not_proof_of_no_charge(self):
        self.assertEqual(check.currency_controls(self.rows), {321:[[13, "DelStone", "50"]]})
        self.assertEqual(self.rows[321][0]["display"], [])
        self.assertEqual(self.rows[277][0]["script"], check.exceptions.KING)
        self.assertEqual(self.rows[277][0]["before"][1:3], [[71], [4, 69, 70]])
