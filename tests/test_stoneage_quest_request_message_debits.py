from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_debits as audit


class MessageDebits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.load_report()
        cls.blocks = audit._catalogue()
        cls.cases = list(audit._cases(cls.blocks,cls.doc["conditions"]))
        cls.data = {(k,j,t):(s,r) for (k,j,t,s),r in zip(cls.cases,cls.doc["openings"],strict=True)}

    def test_source_scope_and_categories(self):
        self.assertEqual((len(self.blocks), len(self.data)),(57,95))
        ids = [n for b in self.blocks.values() for n in b["item_numeric_refs"]["DelItem"]]
        self.assertEqual((len(ids),len(set(ids))),(70,44))
        self.assertEqual(Counter(b["event_number"] for b in self.blocks.values()),{-1:56,28:1})
        self.assertEqual(self.doc["summary"]["primary"],
                         dict(skipped=48,reasserted=5,removed=3,retained=2,service=4))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_no_skipped_debit_mistaken_for_an_exchange(self):
        n = 0
        for (key,j,tag),(state,row) in self.data.items():
            target = self.blocks[key]["script_block_ordinal"]
            if tag!="primary" or target in row["checks"]:
                continue
            n += 1
            self.assertIn("GetItem",self.blocks[key]["source_operations"])
            self.assertEqual(row["post"],audit._post(state))
            self.assertFalse(row["ops"])
            fake = dict(row,checks=[target,target],groups=[j,j])
            with self.assertRaises(ValueError):
                audit._verify_opening(self.blocks[key],key,j,tag,state,fake)
        self.assertEqual(n,48)

    def test_stops_are_not_pet_transfers(self):
        stops = []
        for (key,j,tag),(s,r) in self.data.items():
            if r["stop"] == audit.STOP:
                stops.append(key)
                self.assertNotIn("post",r)
                with self.assertRaises(ValueError):
                    audit._verify_opening(self.blocks[key],key,j,tag,s,dict(r,post=audit._post(s)))
            if tag == "with17":
                self.assertEqual(r["checks"],[0,0])
                self.assertEqual(r["post"],audit._post(s))
        self.assertEqual(len(set(stops)),4)

    def test_distinct_groups_and_real_slots(self):
        key = audit.RETURN
        low, second = self.data[key,2,"primary"]
        self.assertEqual(low.level,0)
        self.assertEqual(second["groups"],[2,2])
        up, joint = self.data[key,1,"both"]
        self.assertEqual(up.end,low.end)
        self.assertEqual(joint["groups"],[1,1])
        for n in range(2,16):
            _,row = self.data[key,1,f"copies{n}"]
            self.assertEqual(row["cleared"],list(range(5,5+n)))
        _,split = self.data[key,1,"split"]
        self.assertEqual(split["cleared"],[6,8])
        self.assertEqual(split["post"][0],[[5,2479],[7,2479]])
        for j in range(1,6):
            state,row = self.data[audit.MISSING,j,"primary"]
            self.assertEqual(row["ops"],[["take",28]])
            self.assertEqual(row["post"],audit._post(state))

    def test_retained_inputs_and_full_bag(self):
        for key,item in ((audit.SINK,19292),(audit.TIGER,19563)):
            before,row = self.data[key,1,"primary"]
            self.assertEqual(row["post"][0],audit._post(before)[0]+[[5+len(before.ids),item]])
            self.assertFalse(row["cleared"])
            full,failed = self.data[key,1,"full"]
            self.assertEqual(failed["credit"],[item])
            self.assertEqual(failed["inserted"],[])
            self.assertEqual(failed["post"],audit._post(full))
            held,same = self.data[key,1,"held"]
            self.assertEqual(same["post"],audit._post(held))

    def test_no_missing_observation_or_mutable_predicate(self):
        rows = self.doc["openings"]
        for bad in (rows[1:], rows[:-1]+rows[:1], rows+rows[:1]):
            with self.assertRaises(ValueError):
                audit._validate(self.blocks,self.cases,bad)
        groups = deepcopy(self.doc["conditions"])
        groups[audit.TIGER][0].reverse()
        with self.assertRaises(ValueError):
            audit._verify_groups(self.blocks,groups)
        bad = deepcopy(rows)
        bad[0]["groups"][0] = False
        with self.assertRaises(ValueError):
            audit._validate(self.blocks,self.cases,bad)


if __name__ == "__main__":
    unittest.main()
