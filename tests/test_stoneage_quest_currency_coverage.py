from copy import deepcopy
import unittest

from tools import stoneage_quest_currency_coverage as audit


class CurrencyCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.summary = cls.doc["summary"]
        cls.scans = {r["opening"]["index"]: r for r in cls.rows if r["opening"]}

    def test_boundaries(self):
        self.assertEqual(self.summary["directives"], {"GetStone": 99, "DelStone": 16})
        self.assertEqual(len({(r["script"], r["line"]) for r in self.rows}), 115)
        self.assertEqual(len({r["catalogue_index"] for r in self.rows if r["section"]}), 113)
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_same_number_does_not_identify_a_section(self):
        unmatched = [r for r in self.rows if r["section"] is None]
        self.assertEqual([r["script"] for r in unmatched], ["extra/event/osaisen", "extra/event/osaisen2"])
        self.assertTrue(all((r["number"], r["fixed"], r["groups"], r["trials"]) == (36, 50, [], [])
                            and r["ordinal"] is None and r["catalogue_index"] is None for r in unmatched))

    def test_credit_is_source_only(self):
        credits = [r for r in self.rows if r["directive"] == "GetStone"]
        self.assertTrue(all(r["role"] == "ACCEPT" and r["section"] and r["fixed"] is not None
                            and not r["trials"] and not r["opening"] for r in credits))
        self.assertEqual(sum(self.summary["credit_groups"].values()), sum(len(r["groups"]) for r in credits))

    def test_openings_and_fixed_price_hold(self):
        self.assertEqual(set(self.scans), {0, 2, 4, 6, 8, 321, 334, 335, 336})
        self.assertEqual(self.summary["with_display"], 8)
        for i in (0, 2, 4, 6, 8):
            self.assertEqual(self.scans[i]["opening"]["display"], [33])
        self.assertEqual([self.scans[i]["opening"]["display"] for i in (334,335,336)], [[2000],[600],[2800]])
        r = self.scans[321]
        self.assertEqual((r["fixed"], r["opening"]["display"], r["groups"], r["trials"]),
                         (50, [], [[1, "charge_preview"]], []))
        self.assertEqual(self.summary["without_trials"], ["giiru/event/giruev2_1", "poru/mary11"])

    def test_uses_final_selection_and_price(self):
        self.assertEqual(self.summary["pools"]["ticket"],
                         dict(samples=155, writes=118, no_insertion=10, to_zero=93, switched=10, repriced=20))
        cases = self.scans[0]["trials"]
        self.assertIn(([33, 36], 36), [(r["quotes"], r["charge"]) for r in cases])
        self.assertIn(([36, 33], 33), [(r["quotes"], r["charge"]) for r in cases])
        self.assertEqual([r["quotes"] for r in cases if r["switched"] and r["charge"]], [[33],[33]])

    def test_grouped_independent_balances(self):
        self.assertEqual(self.summary["with_write"], 12)
        self.assertEqual(self.summary["pools"]["request"],
                         dict(samples=34, writes=22, no_insertion=8, to_zero=18, switched=0, repriced=0))
        self.assertEqual(self.summary["pools"]["quiz"],
                         dict(samples=39, writes=21, no_insertion=6, to_zero=6, switched=0, repriced=0))
        self.assertEqual({r["charge"] for r in self.scans[334]["trials"]}, {None, 2000, 2760})

    def test_zero_is_a_write(self):
        row = dict(fixed=50, trials=[])
        audit._trial(row, "test", [0], "", 50, 0, [0], [], quotes=[50])
        audit._trial(row, "test", [1], "", 0, 0, [], [])
        self.assertEqual([t["charge"] for t in row["trials"]], [50, None])

    def test_rejects_wrong_quote_and_unexplained_balance(self):
        for after, writes, quotes in [(0, [], [50]), (0, [0], [49]), (1, [1], [50]), (0, [False], [50])]:
            with self.subTest(after=after, writes=writes, quotes=quotes), self.assertRaises(ValueError):
                audit._trial(dict(fixed=50, trials=[]), "test", [0], "", 50, after, writes, [], quotes=quotes)

    def test_no_double_count_at_same_address(self):
        r = deepcopy(self.scans[334])
        r["trials"].append(deepcopy(r["trials"][0]))
        with self.assertRaisesRegex(ValueError, "repeated trial"):
            audit.summary([r])

    def test_rejects_source_drift(self):
        doc = audit._load(audit.NAME, audit.PIN)
        doc["source_scripts"][0]["branches"][0]["amount"]["level_multiplier_literal"] += 1
        with self.assertRaisesRegex(ValueError, "amount differs"):
            audit._source(doc, audit.frozen_catalogue()["source_event_blocks"], audit.current.report()["entries"])
