from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_service_decisions as audit


class ServiceDecisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = audit.cases()
        cls.doc, cls.entries = audit.collect()
        cls.trials = cls.doc["trials"]
        cls.blocks = {(r["script_path"],r["script_block_ordinal"]):r
                      for r in audit.frozen_catalogue()["source_event_blocks"]}

    def test_each_group_retains_final_selection(self):
        self.assertEqual(len(self.inputs),63)
        self.assertEqual(self.doc["summary"]["section_stops"],
                         {audit.TEAM:9,audit.PET:17,audit.RANDOM:33})
        self.assertEqual(sum(len(r["scans"]) for r in self.entries),261)
        self.assertFalse(any(self.doc["limits"].values()))
        for row in self.entries:
            last = row["scans"][-1]
            hits = [(i,j) for i,j in zip(last[1],last[2]["ExChangeManEventCheck"],strict=True) if j>0]
            self.assertEqual(hits,[(row["ordinal"],row["group"])]*2)
            self.assertNotIn("AcceptDel",last[2])
            self.assertEqual(last[4],row["stop"])
            self.assertIsNone(last[3])
            self.assertEqual(len([s for s in row["scans"] if s[0]==8]),1)

    def test_identify_two_previous_unbound_stops(self):
        cases = {r["script"]:r for r in self.entries if r["script"] in
                 ("extra/event/marju","jaruga/event/event20_4")}
        self.assertEqual(len(cases),2)
        for row in cases.values():
            self.assertEqual((row["ordinal"],row["group"],row["stop"]),(1,1,audit.RANDOM))
            self.assertEqual(row["debit"],"not_entered")
            self.assertEqual(row["scans"][-1][5:],[[],[],[]])

    def test_different_pages_and_independent_declines(self):
        counts = Counter()
        for row in self.entries:
            scans = row["scans"]
            at = next(i for i,s in enumerate(scans) if s[0]==8)
            self.assertEqual(scans[at-1][3],audit.OFFER)
            self.assertEqual(scans[at],[8,[],{},None,"return",[],[],[]])
            self.assertEqual(scans[at+1][0],4)
            self.assertEqual(scans[-2][3],audit.FINAL)
            counts[at-1, len(scans)-at-3] += 1
        self.assertEqual(counts,{(0,0):57,(1,0):3,(0,1):1,(0,2):1,(0,3):1})

    def test_debit_success_and_slot_effect_separate(self):
        random = [r for r in self.entries if r["stop"] == audit.RANDOM]
        self.assertEqual(Counter(r["debit"] for r in random),
                         dict(not_entered=3,returned_without_clear=5,slot_cleared=26))
        for row in random:
            last = row["scans"][-1]
            self.assertEqual("EventDelItem" in last[2],row["debit"]!="not_entered")
            self.assertEqual(last[6]==[5],row["debit"]=="slot_cleared")

    def test_cannot_reassign_service_or_publish_interrupted_state(self):
        index = next(i for i,r in enumerate(self.entries) if r["debit"]=="slot_cleared")
        case = self.inputs[index]
        b = self.blocks[case["script"],case["ordinal"]]
        for col,value in ((0,8),(3,audit.FINAL),(4,"return"),(5,[]),(6,[6]),(7,[])):
            bad = deepcopy(self.trials[index])
            bad[0][-1][col] = value
            with self.assertRaises(ValueError):
                audit._entry(case,bad,b)
        with self.assertRaises(ValueError):
            audit._entry(dict(case,service="GetPet"),self.trials[index],b)
        with self.assertRaises(ValueError):
            audit._package(self.inputs[:-1],self.trials)

    def test_private_source_missing(self):
        with TemporaryDirectory() as root, self.assertRaises((ValueError,FileNotFoundError)):
            audit._measure(Path(root),self.inputs)


if __name__ == "__main__":
    unittest.main()
