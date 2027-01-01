from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_message_reply_evidence as audit


class MessageChecks(unittest.TestCase):
    def setUp(self):
        self.state=audit.lab.ordinary.Start()
        self.ref=dict(status="selected",ordinal=0,group=1,selected=[0,1],physical_selected=[0,1],
                      header=[0,32,231],effect=None,script="unit",section="example")
        self.raw=[[0],[1],[0,32,231],"return",None]
        self.target=self.ref,self.state,self.raw

    def identity(self,actions):
        return audit.digest([self.ref,audit.lab.ordinary._post(self.state),self.raw,actions,[1,1,2,0]])

    def test_initial_and_terminal_window(self):
        good=[32,32,4]
        result=audit._reply(self.target,good,self.identity(good),[1,1,2,0])
        self.assertEqual(result["physical"],[0,1])
        for actions in ([4],[32],[32,8],[32,4,4],[32,4.0],[]):
            with self.subTest(actions=actions), self.assertRaises(ValueError):
                audit._reply(self.target,actions,self.identity(actions),[1,1,2,0])

    def test_changed_physical_address(self):
        actions=[32,32,4]
        self.ref["physical_selected"]=[3,2]
        with self.assertRaises(ValueError):
            audit._reply(self.target,actions,self.identity(actions),[1,1,2,0])


class MessageEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=audit.report()
        cls.positions={(p["source"],p["index"]):p for r in cls.result["entries"] for p in r["positions"]}

    def test_groups_are_not_input_totals(self):
        summary=self.result["summary"]
        self.assertEqual((summary["groups"],summary["positions"],summary["scripts"],summary["sections"]),
                         (1046,1095,238,568))
        self.assertEqual(summary["outcomes"],dict(acknowledged=982,silent=55,redirected=5,held=3,service_stop=1))
        self.assertEqual(summary["sources"]["base"],dict(acknowledged=948,silent=42,redirected=52,held=3,service_stop=1))
        self.assertEqual(summary["sources"]["alternate"],dict(acknowledged=34,silent=13,redirected=2))
        self.assertEqual(len(self.positions),1095)
        self.assertFalse(any(self.result["limits"].values()))

    def test_never_answer_a_missing_window(self):
        for key,p in self.positions.items():
            if p["status"]!="acknowledged":
                self.assertNotIn("replies",p)
                continue
            self.assertEqual(p["replies"][-1],4)
            if key in (("base",716),("base",717)):
                self.assertEqual(p["replies"],[32]*8+[4])
                self.assertEqual(p["page_checks"],[1]*8+[2,0])
            else:
                self.assertEqual(p["replies"],[4])
                self.assertEqual(p["page_checks"],[])

    def test_multiple_inputs_not_overwritten(self):
        self.assertEqual(Counter(len(r["positions"]) for r in self.result["entries"]),{1:998,2:47,3:1})
        for r in self.result["entries"]:
            for p in r["positions"][1:]:
                self.assertEqual(p["source"],"alternate")
                self.assertEqual(r["positions"][0]["status"],"redirected")

    def test_moved_reply_rejected(self):
        changed=deepcopy(audit._load(audit.NAME,audit.PIN))
        a,b=changed["records"][:2]
        a[3]=b[3]
        changed["sha256"]=audit.digest(changed["records"])
        with self.assertRaisesRegex(ValueError,"different actor"):
            audit._records(changed)
