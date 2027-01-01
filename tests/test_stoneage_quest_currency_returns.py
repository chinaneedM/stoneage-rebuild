from copy import deepcopy
import unittest

from tools import stoneage_quest_currency_returns as evidence


class NumericalGuards(unittest.TestCase):
    def test_payment_is_not_inferred_from_quote(self):
        trace = dict(stop="return", decline=False, selected=[[0,1],None], headers=[[12,235]], replies=[8],
                     balances=[[[33],[],99],[[],[],99]])
        self.assertIsNone(evidence._wallet(trace, 99, -33, ([1,430],1))["written_at"])
        trace["balances"][1][-1] = 66
        with self.assertRaisesRegex(ValueError, "without write"):
            evidence._wallet(trace, 99, -33, ([1,430],1))

    def test_final_balance_is_not_a_receipt(self):
        row = dict(stop="return", decline=False, selected=[[0,1]]*3, headers=[[12,235],[1,430]], replies=[4,1],
                   balances=[[[],[],99],[[],[],99],[[100],[199],199]])
        self.assertEqual(evidence._wallet(row, 99, 100, ([1,430],1))["change"],100)
        bad = deepcopy(row)
        bad["balances"][1:] = [[[100],[199],199],[[],[],199]]
        with self.assertRaisesRegex(ValueError, "unexpected balance"):
            evidence._wallet(bad, 99, 100, ([1,430],1))
        bad = deepcopy(row)
        bad["balances"][-1][1] = [199,199]
        with self.assertRaisesRegex(ValueError, "unexpected balance"):
            evidence._wallet(bad, 99, 100, ([1,430],1))

    def test_material_slot_identity(self):
        ref = dict(before=[[[5,7],[6,7],[7,3]]], debit=dict(terms=[[7,None],[9,2]]))
        first, second = evidence._materials(ref,[6])
        self.assertEqual(first, dict(item=7,quantity=None,supplied=[5,6],cleared=[6],retained=[5]))
        self.assertEqual(second, dict(item=9,quantity=2,supplied=[],cleared=[],retained=[]))
        for slots in ([5,5],[7],[8]):
            with self.assertRaises(ValueError):
                evidence._materials(ref,slots)

    def test_wrong_input_or_repeated_credit_rejected(self):
        t = {14: (dict(before=[], section="section", getstone=2500), None, [])}
        for rows in ([], [[14,"changed",{},{}]], [[14,"changed",{},{}]]*2):
            with self.assertRaises(ValueError):
                list(evidence._input_rows(rows,t))

    def test_coverage_preserves_base_and_rejects_duplicates(self):
        source = dict(script="fixture",ordinal=0,role="ACCEPT",section="section")
        base = [dict(source, groups=[dict(group=1,status="opening_only")])]
        mark = dict(source,group=1,index=14,prior="opening_only")
        out = evidence._coverage(base,[mark])
        self.assertEqual(out[0]["groups"][0]["status"],"returned")
        self.assertEqual(base[0]["groups"][0]["status"],"opening_only")
        for rows in ([mark,mark], [dict(mark,section="different")]):
            with self.assertRaises(ValueError):
                evidence._coverage(base,rows)


class CurrencyReturns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = evidence.report()
        cls.rows = {r["index"]:r for r in cls.doc["credits"]}
        cls.controls = {r["index"]:r for r in cls.doc["controls"]}
        cls.fees = {(r["index"],r["case"]):r for r in cls.doc["fees"]}

    def test_binding_original_source_and_alternatives(self):
        counts = self.doc["summary"]
        self.assertEqual((counts["groups"],counts["scripts"],counts["sections"]), (87,11,78))
        self.assertEqual(counts["prior"], dict(comparison_only=24,opening_only=63))
        self.assertEqual(counts["comparisons"],53)
        self.assertEqual((counts["with_credit"],counts["cleared"],counts["inserted"]), (87,249,1))
        self.assertEqual(counts["patterns"], dict(explicit_retained=48,omitted_cleared=39))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_missing_quantity_and_one_extra_unit(self):
        self.assertEqual(self.doc["summary"]["explicit_short"], [14])
        before = self.rows[14]
        after = self.controls[14]
        self.assertEqual(before["funds"],after["funds"])
        self.assertEqual(before["funds"]["final"],2599)
        self.assertEqual([before["effects"]["removed"],after["effects"]["removed"]],[[],[]])
        self.assertEqual(after["comparison"]["added"],[12,20025])

    def test_full_bag_removals_precede_insertion(self):
        row = self.rows[163]
        self.assertEqual([s for s,_ in row["effects"]["removed"]],[*range(6,20),5])
        self.assertEqual(row["effects"]["added"], [[5,2481]])
        self.assertEqual(row["funds"]["final"],20099)
        self.assertNotIn(163,self.controls)

    def test_missing_item_and_negative_control(self):
        counts = self.doc["summary"]
        self.assertEqual(counts["missing"],[163,164,*range(166,177)])
        self.assertEqual(counts["also_cleared"],[164,*range(166,177)])
        self.assertEqual(counts["credit_changed"],[])
        self.assertFalse(self.controls[165]["comparison"]["declared"])
        self.assertFalse(self.controls[165]["comparison"]["extra_cleared"])
        self.assertTrue(all(r["comparison"]["prior_removals_unchanged"] for r in self.controls.values()))

    def test_ten_distinct_offers_and_one_physical_slot(self):
        for i in range(75,85):
            r = self.rows[i]
            self.assertEqual(r["funds"]["final"],1248)
            self.assertEqual(r["effects"]["removed"],[[5,2708]])
            self.assertEqual(r["before"][0][1],[6,2709+i-75])

    def test_fixed_price_and_failures(self):
        self.assertEqual(len(self.fees),14)
        self.assertEqual(self.fees[111,"baseline"]["funds"]["change"],0)
        self.assertEqual(self.fees[321,"baseline"]["funds"]["final"],49)
        self.assertEqual(self.doc["summary"]["debited"],9)
        self.assertEqual(self.doc["summary"]["paid_not_inserted"],4)
        for i in (111,321):
            self.assertEqual(self.fees[i,"exact"]["inserted"],[5])
            self.assertEqual(self.fees[i,"extra"]["funds"]["final"],1)
            for tag in ("short","decline"):
                self.assertIsNone(self.fees[i,tag]["funds"]["written_at"])
            for tag in ("factory","insert"):
                self.assertEqual(self.fees[i,tag]["funds"]["final"],0)
                self.assertEqual(self.fees[i,tag]["inserted"],[])

    def test_additive_coverage(self):
        after = self.doc["coverage"]["ACCEPT"]
        self.assertEqual((after["groups"],after["changed"]), (654,228))
        self.assertEqual(after["current"], dict(returned=359, service_stop=141, declined=3,
                         comparison_only=8, opening_only=98, masked=23, redirected=16, before_open=2,
                         observer_stop=1, notice=3))
        changed = [g for r in self.doc["entries"] for g in r["groups"] if "settlement" in g]
        self.assertEqual(len(changed),88)
        self.assertEqual(len({g["settlement"]["index"] for g in changed}),88)
        self.assertTrue(all(g["status"] == "returned" for g in changed))
        self.assertEqual(evidence.baseline.current.report()["summary"]["ACCEPT"]["current"]["returned"],271)
