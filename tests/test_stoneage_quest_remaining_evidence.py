from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_remaining_evidence as audit


class ReceiptGuards(unittest.TestCase):
    def test_order_and_repeat_are_required(self):
        rows = [[12,"a"],[14,"b"]]
        sample = dict(schema="stoneage.quest.fixture.r1", inputs="test", repeat=2, rows=2,
                      sha256=audit.digest(rows), records=rows, player_write=False)
        for faults in (dict(repeat=1),dict(player_write=True),dict(inputs="moved"),
                       dict(records=rows[::-1],sha256=audit.digest(rows[::-1]))):
            with self.subTest(faults=faults), self.assertRaises(ValueError):
                audit._records(dict(sample,**faults),[12,14],"fixture","test")

    def test_keep_distinct_indices_and_original_snapshot(self):
        owner = dict(script="a",ordinal=2,section="one",role="ACCEPT",number=-1)
        before = [dict(owner,groups=[dict(group=1,status="comparison_only"),dict(group=2,status="declined")])]
        first = dict(owner,index=0,group=1,status="returned")
        other = dict(owner,index=0,group=2,status="service_stop")
        original = deepcopy(before)
        out = audit._overlay(before,[first],[other])
        self.assertEqual([g["response"]["source"] for g in out[0]["groups"]],["quote","roster"])
        with self.assertRaises(ValueError):
            audit._overlay(before,[first],[first])
        with self.assertRaises(ValueError):
            audit._overlay(before,[dict(first,section="two")],[])
        self.assertEqual(original,before)


class RemainingEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = audit.report()
        cls.priced = {r["index"]:r for r in cls.result["quotes"]}
        cls.teams = {r["index"]:r for r in cls.result["rosters"]}

    def test_all_confirmations_bound_to_the_archived_offer(self):
        self.assertEqual(len(self.priced),8)
        self.assertEqual(Counter(r["price"] for r in self.priced.values()),{33:5,600:1,2000:1,2800:1})
        for r in self.priced.values():
            self.assertEqual(r["status"],"returned")
            self.assertEqual(r["funds"]["initial"],99)
            self.assertNotEqual(r["answer"],r["refusal"])
            self.assertFalse(r["effects"]["removed"])
            self.assertFalse(r["before"][0])

    def test_hold_initial_balance_constant(self):
        for i,r in self.priced.items():
            if i < 10:
                self.assertEqual(r["funds"]["final"],66)
                self.assertEqual(r["effects"]["added"],[[5,r["item"]]])
            else:
                self.assertIsNone(r["funds"]["written_at"])
                self.assertEqual(r["funds"]["final"],99)
                self.assertFalse(r["effects"]["changed"])
        doc = audit._load(audit.QUOTES,audit.QUOTE_PIN)
        for trial in (0,-1):
            damaged = deepcopy(doc)
            yes = damaged["records"][trial][2]
            yes["balances"][1][1] = [66]
            damaged["sha256"] = audit.digest(damaged["records"])
            with self.assertRaises(ValueError):
                audit._quotes(damaged)

    def test_roster_exceptions(self):
        self.assertEqual(len(self.teams),35)
        self.assertEqual(self.teams[36]["status"],"notice")
        self.assertIsNone(self.teams[36]["stop"])
        self.assertEqual(self.teams[71]["before"][1:3],[[35],[]])
        self.assertEqual(self.teams[74]["before"][1:3],[[],[35]])
        self.assertEqual([i for i,r in self.teams.items() if r["selected"] != [r["ordinal"],r["group"]]],[15,16])
        for i,r in self.teams.items():
            self.assertNotIn("post",r)
            if i != 36:
                self.assertEqual((r["status"],r["stop"]),("service_stop",audit.rosters.checks.STOP))

    def test_no_post_service_result_or_target_substitution(self):
        doc = audit._load(audit.ROSTERS,audit.ROSTER_PIN)
        for change in (dict(post=[]),dict(stop="return"),dict(selected=[-1,-1]),dict(cleared=[5]),dict(pending=[])):
            trial = deepcopy(doc)
            trial["records"][0][2]["final"].update(change)
            trial["sha256"] = audit.digest(trial["records"])
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._rosters(trial)

    def test_no_other_role_or_opening_promoted(self):
        self.assertFalse(any(self.result["limits"].values()))
        acc = self.result["coverage"]["ACCEPT"]
        self.assertEqual((acc["groups"],acc["changed"]),(654,335))
        self.assertEqual(acc["current"],dict(returned=367,service_stop=239,declined=2,masked=23,
                         redirected=16,before_open=2,observer_stop=1,notice=4))
        additions = [g["response"] for row in self.result["groups"] for g in row["groups"] if "response" in g]
        self.assertEqual(Counter(r["prior"] for r in additions),{"comparison_only":5,"opening_only":37,"declined":1})
        self.assertEqual([r["index"] for r in additions if r["prior"]=="declined"],[71])
