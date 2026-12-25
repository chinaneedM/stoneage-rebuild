from copy import deepcopy
import unittest

from tools import stoneage_quest_request_pair_coverage as survey


class PairCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args = survey.request_index(), survey.fixed.sites.site_report(), survey.fixed.report(), list(survey._additional())

    def test_no_unobserved_endpoints(self):
        d = survey._combine(*self.args)
        self.assertEqual(len(d["pairs"]), 28)
        self.assertEqual(d["classes"], dict(same_sequence=16, independent_input=4, offer_declined=6,
                                            service_stop=1, conflicting_flags=1))
        self.assertEqual(sum(map(len, d["others"].values())), 24)
        self.assertFalse(any(d["limits"].values()))
        self.assertEqual(d["minus_one_sections"], 23)
        self.assertEqual([r["number"] for r in d["pairs"] if not all(r["closed"])], [65])
        self.assertEqual([r["number"] for r in d["pairs"] if r["kind"]=="conflicting_flags"], [38])

    def test_section_owner_substitution(self):
        cat, *rest = deepcopy(self.args)
        next(g for g in cat["groups"] if g["event_number"] == 44)["accept_keys"][0][1] = 2
        with self.assertRaises(ValueError):
            survey._combine(cat, *rest)

    def test_duplicate_or_missing_case(self):
        *rest, entries = self.args
        for wrong in (entries[:-1], entries + entries[:1], [entries[0]] + entries[:-1]):
            with self.assertRaises(ValueError):
                survey._combine(*rest, wrong)

    def test_unconfirmed_cannot_become_success(self):
        *rest, entries = self.args
        wrong = [(n, a, b, "same_sequence" if n==38 else kind, pin) for n,a,b,kind,pin in entries]
        with self.assertRaises(ValueError):
            survey._combine(*rest, wrong)


if __name__ == "__main__":
    unittest.main()
