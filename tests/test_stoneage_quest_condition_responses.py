from copy import deepcopy
from collections import Counter
import unittest

from tools import stoneage_quest_condition_responses as audit


class MessageGuard(unittest.TestCase):
    def test_silence_cannot_receive_a_reply(self):
        before = [[],[],[],1,20]
        ref = dict(before=before,header=None,early_change=None)
        with self.assertRaises(ValueError):
            audit._message(146,ref,dict(reply=4,post=before))
        reply = audit._message(146,ref,dict(reply=None,post=before))
        self.assertEqual(reply["status"],"silent")

    def test_first_window_and_reply_are_separate(self):
        before = [[[5,2593]],[],[],5,20]
        current = [[],[],[],5,20]
        r = dict(before=before,header=[0,4,231],early_change=[[["remove"]],[5],[],[],current])
        with self.assertRaises(ValueError):
            audit._message(138,r,dict(reply=4,post=before))
        self.assertTrue(audit._message(138,r,dict(reply=4,post=current))["changed"])
        with self.assertRaises(ValueError):
            audit._message(138,dict(r,early_change=None),dict(reply=4,post=before))

    def test_actor_and_destination_are_both_required(self):
        source = dict(script="example",before=[[],[],[],1,20],status="MESSAGE",target=dict(section="b"),
                      selected=[3,1],trace="sample",ordinal=2,field30=0,field30_read=False)
        actual = dict(script="example",before=source["before"],selection_type="MESSAGE",selected=[3,1],
                      selected_section="b",opening="sample",evidence=dict(status="silent"))
        self.assertEqual(audit._bind(source,actual),actual["evidence"])
        for faults in (dict(selected=[2,1]),dict(selected_section="a"),dict(before=[[],[],[],2,20])):
            with self.subTest(faults=faults), self.assertRaises(ValueError):
                audit._bind(source,dict(actual,**faults))


class ConditionResponses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit.report()
        cls.rows = {r["index"]:r for r in cls.report["entries"]}

    def test_denominators_and_no_random_result(self):
        summary = self.report["summary"]
        self.assertEqual((summary["trials"],summary["inputs"]),(193,178))
        self.assertEqual(summary["outcomes"],dict(MESSAGE=56,REQUEST=15,ACCEPT=7,random_stop=114,empty_return=1))
        self.assertEqual(summary["without_independent_control"],68)
        self.assertEqual(self.rows[180]["result"]["status"],"empty_return")
        self.assertFalse(any(self.report["limits"].values()))
        for r in self.rows.values():
            if not r["target"]:
                self.assertEqual(set(r["result"]),{"status","stop","independent"})

    def test_distinct_effects(self):
        self.assertEqual(self.report["summary"]["early"],[39,70,138])
        self.assertEqual(self.report["summary"]["messages"],dict(acknowledged=53,silent=3))
        for i in (39,70):
            row = self.rows[i]
            self.assertTrue(row["result"]["early"][0])
            self.assertFalse(row["result"]["changed"])
        self.assertEqual(self.rows[138]["result"]["post"],[[],[],[],5,20])
        self.assertEqual([i for i,r in self.rows.items() if r["result"]["status"]=="silent"],[146,149,150])

    def test_repeated_inputs_keep_separate_occurrences(self):
        counts = Counter(r["input_id"] for r in self.rows.values())
        self.assertEqual(Counter(counts.values()),{1:165,2:11,3:2})
        for pair in ([113,120],[163,167,171]):
            self.assertEqual(len({self.rows[i]["input_id"] for i in pair}),1)
            self.assertEqual(len({self.rows[i]["result"]["trace"] for i in pair}),1)

    def test_reject_evidence_with_substituted_identity(self):
        data=deepcopy(audit._load(audit.NAME,audit.PIN))
        data["records"][0][1]=data["records"][1][1]
        data["sha256"]=audit.digest(data["records"])
        with self.assertRaisesRegex(ValueError,"different message address"):
            audit._messages(data)

    def test_no_grant_is_not_a_positive_take(self):
        for pos in (116,119):
            row=self.rows[pos]
            self.assertEqual(row["result"]["status"],"no_grant")
            self.assertEqual(row["result"]["post"],row["before"])
        for pos in (255,271,281,282):
            self.assertEqual(self.rows[pos]["result"]["status"],"positive_take")
        self.assertEqual(self.rows[6]["result"]["effects"]["added"],[[6,2697]])
        self.assertEqual(self.rows[17]["result"]["funds"]["final"],1099)
        self.assertEqual(self.rows[17]["result"]["effects"]["removed"],[[5,2786]])

    def test_switches_use_four_sources_of_existing_evidence(self):
        rows=[r for r in self.rows.values() if r["status"] in ("REQUEST","ACCEPT")]
        self.assertEqual(Counter(r["result"]["source"] for r in rows),
                         dict(independent_issue=5,issue_replies=4,mail=2,ordinary=3,switch=8))
        self.assertEqual([r["index"] for r in rows if r["result"]["source"]=="issue_replies"],[22,25,270,283])
        self.assertEqual([r["index"] for r in rows if r["result"]["source"]=="switch"],[6,17,116,119,255,271,281,282])
