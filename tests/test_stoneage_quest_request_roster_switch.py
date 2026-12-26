from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_roster_switch as audit
from tools.stoneage_quest_exchange_remaining import _selected


def selected(scan):
    if scan[4] == audit.LOOKUP:
        raise ValueError("incomplete predicate")
    return _selected(dict(checks=scan[2], returns=scan[3]))


class RosterSwitchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.collect()
        cls.cases = audit._source()
        cls.held = audit._handoff()

    def test_three_distinct_confirmation_inputs(self):
        totals = Counter()
        for case, row in zip(self.cases, self.doc["entries"], strict=True):
            actions = row["scans"]
            self.assertEqual(actions["cancel_short"], [8,None,[],{},"return",[],0])
            self.assertEqual(selected(actions["opening"]), case["selected"])
            self.assertNotEqual(case["selected"], case["short"]["selected"])
            self.assertEqual(selected(actions["decision_short"]), case["short"]["selected"])
            self.assertEqual(selected(actions["decision_full"]), case["selected"])
            self.assertEqual(actions["decision_short"][1], audit.FINAL)
            self.assertEqual(actions["decision_full"][1], audit.FINAL)
            for key in ("confirm_early", "confirm_late", "confirm_restored"):
                scan = actions[key]
                totals[key,scan[4]] += 1
                expected = case["selected"] if key == "confirm_restored" else case["short"]["selected"]
                self.assertEqual(selected(scan), expected)
                self.assertNotIn("AcceptDel", scan[3])
                if scan[4] == "return":
                    self.assertEqual((expected[0],scan[5],scan[6]), (9,[],0))
                    self.assertNotIn("EventFile", scan[3])
                else:
                    self.assertEqual(scan[5], ["_NPC_AcceptDel"])
                    self.assertEqual(scan[3]["EventFile"], [expected[1]])
        self.assertEqual(totals, {("confirm_early",audit.decisions.STOP):24, ("confirm_early","return"):6,
                                  ("confirm_late",audit.decisions.STOP):24, ("confirm_late","return"):6,
                                  ("confirm_restored",audit.decisions.STOP):30})
        self.assertEqual(self.doc["summary"]["static_short_same_header"],22)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_previous_standalone_notice_is_not_a_reply_result(self):
        case = self.cases[3]
        scan = self.doc["entries"][3]["scans"]["decision_short"]
        self.assertEqual(case["short"]["header"], [0,1,231])
        self.assertEqual(selected(scan), [5,1])
        self.assertEqual(scan[1], audit.FINAL)

    def test_kiku_request_post_is_exact_message_input(self):
        self.assertEqual(audit._post(self.held), [[[5,2456]],[],[],1,20])
        self.assertEqual(len(self.doc["controls"]), 14)
        for r in self.doc["controls"]:
            scan = r["scan"]
            if r["case"] in ("threshold","above","fifth"):
                self.assertEqual(scan[1:6], [None,[0],{},audit.LOOKUP,["_NPC_ExChangeManEventCheck"]])
                self.assertEqual(scan[6], 7 if r["case"] == "fifth" else 3)
            elif r["input"][0]:
                self.assertEqual((selected(scan), scan[1]), ([2,1], [0,4,231]))
            else:
                self.assertEqual((selected(scan), scan[1]), ([3,1], [0,12,234]))

    def test_cannot_reuse_original_confirmation_or_invent_transfer(self):
        base = self.doc["entries"][0]["scans"]
        for label, field, value in (("decision_short", 2, [0]), ("cancel_short",0,True),
                                    ("confirm_late",3,base["confirm_restored"][3]),
                                    ("confirm_late",4,"return"), ("confirm_early",5,[]),
                                    ("confirm_restored",3,{"AcceptDel":[1]})):
            with self.subTest(label=label,field=field), self.assertRaises(ValueError):
                scans = deepcopy(base)
                scans[label][field] = value
                audit._check_switch(self.cases[0], [scans[k] for k in audit.PHASES])

    def test_reject_name_inference_and_crossed_item_states(self):
        rows = self.doc["controls"]
        with self.assertRaises(ValueError):
            audit._check_name(self.held, "empty", rows[0]["scan"])
        row = deepcopy(rows[4]["scan"])
        row[3] = {"ExChangeManEventCheck":[1]}
        with self.assertRaises(ValueError):
            audit._check_name(audit.Start(), "threshold", row)

    def test_reject_reordered_or_modified_receipt(self):
        for key in ("group", "trace_sha256"):
            bad = deepcopy(self.doc)
            bad["entries"][0][key] = bad["entries"][1][key]
            with patch.object(audit,"_load",return_value=bad), patch.object(audit,"_source",return_value=self.cases), \
                    patch.object(audit,"_handoff",return_value=self.held), self.assertRaises(ValueError):
                audit.collect()

    def test_unknown_call_stops_and_clears_roster(self):
        probe = Mock()
        probe.stage.side_effect = ValueError("unexpected service")
        with self.assertRaisesRegex(ValueError,"unexpected service"):
            audit._scan(probe,b"",self.held,[[524,0,15]],{}, {})
        self.assertEqual(probe.roster, ())
        probe.stage.assert_called_once()

    def test_missing_inputs_must_not_silently_use_public_data(self):
        with TemporaryDirectory() as root, self.assertRaises((FileNotFoundError,ValueError)):
            audit._measure(Path(root),self.cases,self.held)


if __name__ == "__main__":
    unittest.main()
