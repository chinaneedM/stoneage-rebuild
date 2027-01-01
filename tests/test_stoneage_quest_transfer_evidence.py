from copy import deepcopy
import unittest

from tools import stoneage_quest_transfer_evidence as audit


class TransferGuard(unittest.TestCase):
    def setUp(self):
        self.before = [[[5,18539],[6,12667]],[63],[],1,20]
        self.block = dict(item_numeric_refs=dict(DelItem=[12667],GetItem=[18540]))
        self.sample = dict(selected=[[3,1],[3,1]],stop=audit.inputs.SERVICE,cleared=[6],
                           requested=[18540],inserted=[6],ops=[["remove"],["create"],["insert"]])

    def run_sample(self, sample, mode="ordinary"):
        return audit._inventory(self.before,self.block,[3,1],sample,mode)

    def test_material_order_and_reuse(self):
        original = deepcopy(self.sample)
        result = self.run_sample(self.sample)
        self.assertEqual(result["removed"],[[6,12667]])
        self.assertEqual(result["added"],[[6,18540]])
        self.assertTrue(result["reused"])
        self.assertEqual(self.sample,original)

    def test_unknown_return_or_incorrect_slot_rejected(self):
        for change in (dict(post=[]),dict(stop="return"),dict(destination=[1,2,3]),
                       dict(cleared=[5]),dict(inserted=[5]),dict(selected=[[3,1],[3,2]])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_sample(dict(self.sample,**change))

    def test_distinct_failure_phases(self):
        failed = dict(self.sample,inserted=[])
        self.assertEqual(self.run_sample(failed,"insert")["added"],[])
        with self.assertRaises(ValueError):
            self.run_sample(failed,"factory")
        failed["ops"] = failed["ops"][:-1]
        self.assertFalse(self.run_sample(failed,"factory")["reused"])

    def test_one_group_once(self):
        owner=dict(script="fixture",ordinal=2,section="sample",number=-1,role="ACCEPT")
        before=[dict(owner,groups=[dict(group=4,status="service_stop")])]
        entry=dict(owner,group=4,index=95,prior="service_stop")
        with self.assertRaisesRegex(ValueError,"duplicate"):
            audit._coverage(before,[entry,entry])
        self.assertNotIn("transfer",before[0]["groups"][0])


class TransferEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]:r for r in cls.doc["entries"]}

    def test_existing_stops_are_not_new(self):
        summary = self.doc["summary"]
        self.assertEqual((summary["groups"],summary["sections"],summary["scripts"]), (69,45,10))
        self.assertEqual(summary["prior"],dict(service_stop=5,opening_only=61,comparison_only=3))
        self.assertEqual(summary["with_prior_stop"],[73,94,104,115,126])
        self.assertEqual(summary["by_form"], dict(absent=4,omitted=32,unresolved=28,explicit=5))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_all_results_stop_before_service_return(self):
        s = self.doc["summary"]
        self.assertEqual((s["cleared"],s["added"],s["reused"],s["failure_samples"]),(60,69,60,138))
        self.assertEqual(s["slots"],{"5":63,"6":2,"7":4})
        for r in self.rows.values():
            self.assertNotIn("post",r)
            self.assertEqual(r["stop"],audit.inputs.SERVICE)
            normal = r["results"]["ordinary"]
            self.assertEqual(bool(normal["removed"]),r["debit_form"] in ("omitted","unresolved"))
            for fault in ("factory","insert"):
                failure = r["results"][fault]
                self.assertEqual(failure["removed"],normal["removed"])
                self.assertEqual(failure["added"],[])
                self.assertNotEqual(failure["trace"],normal["trace"])

    def test_explicit_quantity_did_not_vacate_slot(self):
        r = self.rows[328]
        self.assertEqual(r["terms"],[[12667,1]])
        self.assertEqual(r["before"][0],[[5,18539],[6,12667]])
        self.assertEqual(r["results"]["ordinary"]["removed"],[])
        self.assertEqual(r["results"]["ordinary"]["added"],[[7,18540]])

    def test_unparsed_operands_not_replaced(self):
        for i in range(94,101):
            r = self.rows[i]
            self.assertIsNone(r["terms"])
            self.assertEqual(r["results"]["ordinary"]["removed"],r["before"][0])
            self.assertEqual(r["results"]["ordinary"]["added"],[[5,2708]])

    def test_only_64_new_stops(self):
        acc = self.doc["coverage"]["ACCEPT"]
        self.assertEqual((acc["groups"],acc["changed"]),(654,292))
        self.assertEqual(acc["current"],dict(returned=359,service_stop=205,declined=3,
                         comparison_only=5,opening_only=37,masked=23,redirected=16,before_open=2,
                         observer_stop=1,notice=3))
        self.assertEqual(sum("transfer" in g for r in self.doc["groups"] for g in r["groups"]),69)
