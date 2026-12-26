import unittest
from tools import stoneage_quest_request_accept_coverage as audit


class ExactCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.table = audit.index.collect()
        cls.evidence = list(audit._evidence(cls.table))
        cls.previous = audit.prior.report()["entries"]
        cls.rows = audit._union(cls.table, cls.evidence, cls.previous)

    def test_disjoint_union(self):
        s = audit._summary(self.rows)
        self.assertEqual(audit.digest(self.rows), audit.SECTIONS_SHA256)
        self.assertEqual((s["scripts"], s["sections"], s["groups"]), (191, 494, 654))
        self.assertEqual(s["outcomes"], dict(selected=613, masked=23, redirected=16, service_stop=2))
        self.assertEqual((s["parsed_full"], s["parsed_partial"], s["parsed_none"]), (441, 35, 3))
        self.assertEqual(s["any_opening"], 441+35+5)
        self.assertEqual(s["prior_overlap"], 51)

    def test_residual_sections(self):
        missing = [r for r in self.rows if not r["opening"]]
        self.assertEqual(len(missing), 13)
        self.assertEqual([audit._key(r) for r in missing if r["groups"]],
                         [("giiru/event/event30_1", 4), ("jaruga/event/kikukuev", 0), ("jaruga/event/kikukuev", 1)])
        self.assertEqual(sum(r["hold"] == "time_stop" for r in missing), 9)
        self.assertIn(audit.index.DAMAGED, map(audit._key, missing))

    def test_missing_duplicate_and_foreign(self):
        key, section, source, j, status = self.evidence[0]
        rest = self.evidence[1:]
        for data in (rest, self.evidence+[self.evidence[0]], [((key[0], -1), section, source, j, status)]+rest,
                     [(key, "0"*64, source, j, status)]+rest, [(key, section, source, True, status)]+rest):
            with self.assertRaises(ValueError):
                audit._union(self.table, data, self.previous)

    def test_previous_is_only_a_cross_check(self):
        first, *rest = self.previous
        for previous in (rest, rest+[rest[0]], [dict(first, opened=False)]+rest,
                         [dict(first, condition="0"*64)]+rest, [dict(first, opened_groups=[99])]+rest):
            with self.assertRaises(ValueError):
                audit._union(self.table, self.evidence, previous)

    def test_no_promotion_from_unresolved(self):
        for tag in ("malformed", "time_stop", "prior_dr"):
            evidence = [(*r[:-1], "selected") if r[-1] == tag else r for r in self.evidence]
            with self.assertRaises(ValueError):
                audit._union(self.table, evidence, self.previous)

    def test_redirects_match_historical_nonselections(self):
        self.assertEqual(sum(len(r["missing_groups"]) for r in self.previous), 9)
        evidence = [(*r[:-1], "selected") if r[0][0].startswith("sainasu/event/nevent03_")
                    and r[-1] == "redirected" else r for r in self.evidence]
        with self.assertRaises(ValueError):
            audit._union(self.table, evidence, self.previous)
