"""Independent archived windows must not turn a declaration into a receipt."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_unnumbered_rechecks as audit


class UnnumberedRechecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]:r for r in cls.doc["entries"]}
        cls.issues = audit.issues.report()["entries"]
        cls.scans = audit.competing.report()["entries"]
        cls.variants = audit.controls.report()["entries"]
        cls.controls = {r["index"]:r for r in cls.variants}

    def test_complete_original_positions(self):
        self.assertEqual(self.doc["summary"],dict(groups=30,sections=23,compared_inputs=296,
            inversions=64,item_controls=27,relations=dict(issue_exclusion=9,debit_requirement=10,other_item=8),
            same_script=5,different_slots=4,other_script=26,other_script_after_issue=2,early_changes=[39,70,138]))
        self.assertEqual(self.doc["sha256"],audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"],"0f4fde89e4decaa62c8d215e58ed7e1ee977435bb5823f6bd6a96bd88bb03982")
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([j for r in self.rows.values() for j in r["inversion_indices"]],
                         [c["index"] for c in self.variants if c["number"] == -1])
        for old,r in zip(self.issues,self.rows.values(),strict=True):
            self.assertEqual({k:r[k] for k in old},old)
            self.assertEqual(r["opening"]["position"],["observations",r["index"]])
            for c in [r["recheck"],*r["other_item_controls"]]:
                if c is None:
                    continue
                original = self.controls[c["index"]]
                self.assertEqual(original["reference"]["index"],r["index"])
                self.assertEqual({k:c[k] for k in original if k in c},{k:original[k] for k in original if k in c})
                self.assertEqual(c["matches_post"], c["before"] == r["post"])
                self.assertTrue({"post","replies","requested"}.isdisjoint(c))

    def test_exclusion_compares_exact_slots(self):
        expected = {13:16,78:82,84:88,117:121,136:138}
        missing = {58:60,61:63,91:93,94:96}
        self.assertEqual({i:r["recheck"]["index"] for i,r in self.rows.items() if r["recheck"]},
                         {**expected,**missing})
        for i,j in expected.items():
            r = self.rows[i]
            self.assertEqual(r["same_script_matches"],[j])
            self.assertEqual(r["recheck"]["term"],["ITEM","!=",r["requested"][0],None,None])
            self.assertEqual(r["post"],self.scans[j]["before"])
            self.assertEqual(self.scans[j]["status"],"MESSAGE")
        self.assertEqual(self.rows[117]["post"][0],[[5,2391],[6,2393],[7,2394]])
        for i,j in missing.items():
            r = self.rows[i]
            self.assertEqual(r["declared_issue"],[2414])
            self.assertEqual((r["same_script_matches"],r["requested"]),([],[]))
            self.assertEqual(r["post"],r["before"])
            self.assertEqual(self.scans[j]["before"],[[[5,2414]],*r["post"][1:]])
            self.assertFalse(r["recheck"]["matches_post"])

    def test_same_actor_at_another_script_is_separate(self):
        changed = [(i,r["other_script_matches"]) for i,r in self.rows.items() if r["added"] and r["other_script_matches"]]
        self.assertEqual(changed,[(78,[47]),(84,[52])])
        self.assertEqual(self.rows[58]["other_script_matches"],[91,101,106])
        for i,r in self.rows.items():
            for j in r["other_script_matches"]:
                self.assertNotEqual(r["script"],self.scans[j]["script"])
                self.assertEqual(r["post"],self.scans[j]["before"])
            self.assertNotIn(i,r["same_script_matches"])
            self.assertNotIn(i,r["other_script_matches"])

    def test_opening_changes_are_separate_observations(self):
        for i,j,n in ((37,39,26),(68,70,25)):
            control, = self.rows[i]["other_item_controls"]
            self.assertEqual(control["index"],j)
            self.assertFalse(control["matches_post"])
            self.assertEqual(control["early_change"],[[["take",n]],[],[],[],control["before"]])
            self.assertEqual(control["before"][0],[])
        r = self.rows[136]
        self.assertEqual(r["recheck"]["early_change"],[[["remove"]],[5],[],[],r["before"]])
        self.assertEqual(r["post"][0],[[5,2593]])
        self.assertEqual(self.rows[13]["other_item_controls"][0]["index"],17)
        self.assertEqual(self.rows[13]["other_item_controls"][0]["status"],"ACCEPT")

    def test_reject_wrong_order_synthetic_receipt_and_shared_trace(self):
        moved = deepcopy(self.rows[117])
        moved["post"][0] = [[5,2391],[6,2394],[7,2393]]
        given = deepcopy(self.rows[58])
        given["post"] = self.scans[60]["before"]
        for i,bad in ((117,moved),(58,given),(58,self.rows[91])):
            with self.subTest(i=i), self.assertRaises(ValueError):
                audit._bind(bad,self.scans[i])
        self.assertEqual(self.rows[58]["opening"]["trace"],self.rows[91]["opening"]["trace"])

    def test_reject_control_swaps_and_changed_early_effects(self):
        for i,j,k in ((58,60,93),(78,82,88),(84,88,89)):
            with self.subTest(index=i), self.assertRaises(ValueError):
                audit._variant(self.rows[i],self.scans[i],self.scans[j],self.controls[k])
        for i,j in ((136,138),(37,39)):
            early = deepcopy(self.scans[j]["early_change"])
            early[1] = [6]
            with self.assertRaises(ValueError):
                audit._variant(self.rows[i],self.scans[i],dict(self.scans[j],early_change=early),
                               dict(self.controls[j],early_change=early))
        with self.assertRaises(ValueError):
            audit._join(self.issues,self.scans,[x for x in self.variants if x["index"] != 16])

    def test_query_is_only_by_standard_opening_index(self):
        for bad in (True,13.0,"13",16,57,284,-1):
            with self.assertRaises(ValueError):
                audit.report(index=bad)
        audit.report(index=136)["recheck"]["position"].clear()
        self.assertEqual(audit.report(index=136)["recheck"]["position"],["observations",138])


if __name__ == "__main__":
    unittest.main()
