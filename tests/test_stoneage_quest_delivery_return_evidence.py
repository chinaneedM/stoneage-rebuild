from collections import Counter
from unittest import TestCase

from tools import stoneage_quest_delivery_return_evidence as audit


class ReturnControls(TestCase):
    def test_multiple_inputs_remain_distinct(self):
        positions=[dict(status=s,index=i,trace=str(i)) for i,s in enumerate(("unchanged","inserted","inserted"))]
        self.assertEqual(audit._paired(positions)["outcome"],"varies_by_input")
        with self.assertRaises(ValueError):
            audit._paired(positions[:2])
        with self.assertRaises(ValueError):
            audit._paired([positions[0]]*3)

    def test_unpaid_quote_cannot_insert(self):
        row=dict(price=150,funds=dict(initial=99,final=99,change=0,written_at=None),effects=dict(added=[]))
        self.assertEqual(audit._money("quote",row)["outcome"],"insufficient")
        with self.assertRaises(ValueError):
            audit._money("quote",dict(row,effects=dict(added=[[5,1]])))
        with self.assertRaises(ValueError):
            audit._money("quote",dict(row,price=99))

    def test_failed_insert_control_is_not_a_baseline(self):
        row=dict(index=321,case="baseline",option=4,fault=None,price=50,
                 funds=dict(initial=99,final=49,change=-50,written_at=2),inserted=[5])
        self.assertEqual(audit._money("fixed",row)["outcome"],"charged_and_inserted")
        for change in (dict(fault="insert"),dict(inserted=[]),dict(index=111),dict(case="decline")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._money("fixed",dict(row,**change))

    def test_partial_delivery_is_not_full_receipt(self):
        effects=dict(added=[[19,1]],requested=[1,2],unfilled=[2],changed=True,removed=[])
        self.assertEqual(audit._ordinary(effects)["outcome"],"partial")
        with self.assertRaises(ValueError):
            audit._ordinary(dict(effects,unfilled=[]))

    def test_no_redirected_or_duplicate_target(self):
        row=dict(script="unit",ordinal=0,group=1,section="source",case="full",status="returned",index=0)
        owner=dict(script="unit",role="ACCEPT",ordinal=0,section="source",
                   groups=[dict(status="redirected",group=1,inputs=[])])
        with self.assertRaisesRegex(ValueError,"unused"):
            audit._bind([owner],dict(other=[row]))
        with self.assertRaisesRegex(ValueError,"multiple"):
            audit._bind([owner],dict(other=[row,row]))
        owner["groups"][0]["status"]="returned"
        with self.assertRaisesRegex(ValueError,"foreign section"):
            audit._bind([owner],dict(other=[dict(row,section="moved")]))


class ReturnEvidence(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=audit.report()

    def test_groups_and_inputs(self):
        d=self.report
        summary=d["summary"]
        print("DELIVERY_RETURN_SUMMARY "+audit.serialize(summary))
        self.assertEqual(len({audit._key(r) for r in d["entries"]}),367)
        self.assertEqual(summary["families"],dict(paired=119,other=2,keyword=30,ordinary=120,
                                                 credit=87,fixed=1,quote=8))
        self.assertEqual(summary["paired_inputs"],dict(inserted=154,missing_item=1,changed=7,unchanged=3))
        self.assertEqual(Counter(len(r["positions"]) for r in d["entries"] if r["family"]=="paired"),
                         {1:96,3:23})
        self.assertFalse(any(d["limits"].values()))

    def test_distinguish_partial_and_unpaid(self):
        s=self.report["summary"]
        self.assertEqual(sorted(s["partial"]),[348,358,368])
        self.assertEqual(sorted(s["insufficient"]),[334,335,336])
        self.assertEqual(s["outcomes"]["ordinary"],dict(inserted=97,partial=3,changed=7,unchanged=13))
        self.assertEqual(s["outcomes"]["keyword"],dict(removed_no_insertion=30))
        self.assertEqual(s["outcomes"]["quote"],dict(charged_and_inserted=5,insufficient=3))
        self.assertEqual(s["outcomes"]["fixed"],dict(charged_and_inserted=1))
        self.assertEqual(s["outcomes"]["credit"],dict(credit=87))
        for r in self.report["entries"]:
            if r["outcome"]=="insufficient":
                self.assertEqual((r["wallet_change"],r["insertions"]),(0,0))
            if r["outcome"]=="partial":
                self.assertEqual((r["insertions"],r["unfilled"]),(1,1))
