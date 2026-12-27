from collections import Counter
from copy import deepcopy
from dataclasses import replace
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

    def test_script_stop_and_independent_other_number_remain_separate(self):
        from tools import stoneage_quest_request_divergent as divergent
        from tools import stoneage_quest_request_random_operands as random

        initial = divergent.load_report()["observations"]["initial"]
        stop = initial[6]
        self.assertEqual(set(stop), {"headers", "replies", "stop", "calls"})
        self.assertEqual((stop["headers"], stop["replies"], stop["calls"]), ([audit.OFFER, audit.FINAL], [4, 1], []))
        key = divergent.PATHS[4], 1
        earlier, other = self.blocks[key[0], 0], self.blocks[key]
        self.assertEqual((earlier["event_number"], other["event_number"]), (20, 22))
        self.assertEqual([self.blocks[key[0], n]["event_number"] for n in (2, 3)], [21, 21])
        control = self.entries[28]
        self.assertEqual((control["script"], control["ordinal"]), key)
        self.assertEqual((control["group"], control["source"], control["stop"]), (1, "other_number", stop["stop"]))
        self.assertEqual(control["before"], initial[5]["post"])
        self.assertEqual(control["before"], [[], [21], [20], 1, 20])
        self.assertEqual([r[0] for r in control["scans"]], [None, 8, 4, 1])
        self.assertNotIn("post", control)
        self.assertEqual(control["debit"], "not_entered")
        arg = random.by_section()[key]
        self.assertEqual((arg["section"], arg["line"]), (control["section"], 22))
        self.assertEqual(arg["slots"], [2490, 2491, 2492, 2493, 2494])
        self.assertNotIn(2488, arg["slots"])

    def test_decline_and_missing_flags_at_the_same_target(self):
        doc = audit.other.collect()
        conditions = audit.other._terms_for(audit.other._targets(audit.coverage.index.collect()[1]), doc["supplements"])
        inputs = list(audit.other._cases(conditions))
        for i, now, end, selected, stop, declined in (
                (8, (21,), (20,), [1, 1], "return", True),
                (9, (21,), (), [-1, -1], "_rand", False),
                (10, (), (20,), [5, 1], "return", False)):
            path, tag, state, roster = inputs[i]
            self.assertEqual(doc["cases"][i], [self.entries[28]["script"], 1, 1, tag])
            self.assertEqual((path, state, roster), (self.entries[28]["script"], audit.Start(now=now, end=end), ()))
            row = doc["observations"][i]
            self.assertEqual((row["selected"], row["stop"], row["declined"]), (selected, stop, declined))
            self.assertEqual(row["headers"], [audit.OFFER] if declined else [None])

    def test_trials_bound_to_owner_and_exact_archived_reads(self):
        for i, (case, trial) in enumerate(zip(self.inputs, self.trials, strict=True)):
            block = self.blocks[case["script"], case["ordinal"]]
            with self.subTest(index=i):
                for field, invalid in (("source", "other"), ("group", float(case["group"])),
                                       ("number", -100), ("state", audit.Start(level=1024))):
                    with self.assertRaises(ValueError):
                        audit._entry(dict(case, **{field:invalid}), trial, block)
                with self.assertRaises(ValueError):
                    audit._entry(case, [trial[0], "0"*64], block)
        with self.assertRaises(ValueError):
            audit._package(self.inputs[::-1], self.trials[::-1])
        first = audit.cases()[28]
        first["header"].clear()
        first["physical_selected"].clear()
        self.assertEqual(self.inputs[28], audit.cases()[28])

    def test_mutating_a_returned_actor_cannot_change_the_original(self):
        case = audit.cases()[28]
        self.assertIsNot(case["state"], self.inputs[28]["state"])
        vars(case["state"])["level"] += 1
        self.assertEqual(audit.cases()[28], self.inputs[28])
        with self.assertRaises(ValueError):
            audit._entry(case, self.trials[28], self.blocks[case["script"], case["ordinal"]])

    def test_native_input_types_are_preserved_even_for_empty_sequences(self):
        case = self.inputs[28]
        state = case["state"]
        for field in ("ids", "now", "end"):
            changed = replace(state, **{field: list(getattr(state, field))})
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit._entry(dict(case, state=changed), self.trials[28], self.blocks[case["script"], case["ordinal"]])
        i = next(i for i, r in enumerate(self.inputs) if r["roster"])
        case = self.inputs[i]
        with self.assertRaises(ValueError):
            audit._entry(dict(case, roster=tuple(map(list, case["roster"]))),
                         self.trials[i], self.blocks[case["script"], case["ordinal"]])

    def test_private_source_missing(self):
        with TemporaryDirectory() as root, self.assertRaises((ValueError,FileNotFoundError)):
            audit._measure(Path(root),self.inputs)


if __name__ == "__main__":
    unittest.main()
