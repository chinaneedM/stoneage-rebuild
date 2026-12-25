from copy import deepcopy
import unittest

from tools import stoneage_quest_request_fixed_coverage as f


class FixedCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = f.sites.site_report()
        cls.cases = list(f._cases())

    def test_exact_denominator(self):
        d = f._build(self.index, self.cases)
        self.assertEqual(d["classes"], {"same_sequence":13, "independent_input":3,
                                       "offer_declined":2, "service_stop":1})
        self.assertEqual(len(d["rows"]), 19)
        self.assertEqual(sum(r["witnesses"] for r in d["rows"]), 27)
        self.assertEqual(sum(map(len, d["other_pairs"].values())), 9)
        self.assertFalse(any(d["limits"].values()))
        self.assertEqual([r["number"] for r in d["rows"] if r["kind"] == "independent_input"], [13,39,40])

    def test_duplicate_and_omitted_cases(self):
        for cases in (self.cases[1:], self.cases+[self.cases[0]], self.cases[:-1]):
            with self.assertRaises(ValueError):
                f._build(self.index, cases)

    def test_nonunique_substitution(self):
        d = deepcopy(self.index)
        next(r for r in d["pairs"] if r["number"] == 44)["qualification"] = "unique_fixed"
        with self.assertRaises(ValueError):
            f._build(d, self.cases)

    def test_observed_offer_or_service_not_a_finish(self):
        for n, key, value in ((15,"declined_header",[0,1,231]), (45,"post",[[],[],[45],60,21]),
                              (39,"changes",[]), (8,"selected",[[1,1]])):
            cases = deepcopy(self.cases)
            row = next(r for r in cases if r[0] == n)
            row[-1][key] = value
            with self.assertRaises(ValueError):
                f._build(self.index, cases)


if __name__ == "__main__":
    unittest.main()
