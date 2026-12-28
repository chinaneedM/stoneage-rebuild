"""Preserve every first-window position across duplicate and redirected inputs."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_roster_comparisons as audit


class MinusRosterComparisons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.raw = audit.openings.load_report()["entries"]
        cls.files = {name:audit._load(name,blob) for name,blob in cls.doc["sources"].items()}

    def test_positions_and_references(self):
        self.assertEqual(self.doc["summary"], dict(
            groups=75, sections=48, primary_inputs=74, short_inputs=72, shared_inputs=12, distinct_inputs=134,
            short_no_match=23, short_redirected=52, same_input=12, different_slots=21,
            external_targets=dict(MESSAGE=15, REQUEST=3, ACCEPT=1), remapped=[15,16], interrupted=[65,66],
            evidence=dict(confirmation_stop=38, decline_only=1, opening_only=34, interrupted=2)))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"], "35d96d920166d829c1a015f04a63a5611da4174d54f2b87b28e72e9d1c45f4ae")
        self.assertFalse(any(self.doc["limits"].values()))
        for i,(raw,r) in enumerate(zip(self.raw,self.rows,strict=True)):
            self.assertEqual({k:r[k] for k in raw},raw)
            self.assertEqual((r["index"],r["position"]),(i,["entries",i]))
            self.assertEqual(r["input_trace"],audit.digest([raw["script"],raw["input"],raw["roster"]]))
            self.assertEqual(r["short_input_trace"],audit.digest([raw["script"],raw["input"],raw["roster"][:-1]]))
            for ref in (r,r["reply_reference"],*r["controls"].values()):
                if ref is None:
                    continue
                self.assertEqual(ref["blob"],self.doc["sources"][ref["source"]])
                value = self.files[ref["source"]]
                for part in ref["position"]:
                    value = value[part]
                self.assertEqual(audit.digest(value),ref["trace"])

    def test_shortened_inputs_and_targets(self):
        exact, slots = [], []
        for i,r in enumerate(self.rows):
            for field,indices in (("input_trace","primary_indices"),("short_input_trace","short_indices")):
                self.assertEqual(r[indices],[j for j,p in enumerate(self.rows) if p[field] == r[field]])
            target = r["short_target"]
            if target is None:
                self.assertEqual(r["short"]["selected"],[-1,-1])
                continue
            j = target["primary_index"]
            if j is None:
                self.assertIsNone(target["same_input"])
                self.assertIsNone(target["differences"])
                continue
            peer = self.rows[j]
            self.assertEqual(target["section"],peer["section"])
            self.assertEqual(r["short"]["selected"],peer["selected"])
            self.assertEqual(r["short"]["reads"],peer["reads"])
            self.assertEqual(r["roster"][:-1],peer["roster"])
            self.assertEqual(r["input"][1:],peer["input"][1:])
            self.assertEqual(target["same_input"],r["short_input_trace"] == peer["input_trace"])
            if target["same_input"]:
                self.assertEqual(target["differences"],[])
                exact.append([i,j])
            else:
                self.assertNotEqual(r["input"][0],peer["input"][0])
                self.assertEqual(target["differences"],["slots"])
                slots.append(i)
            self.assertIsNone(peer["reply_reference"])
        self.assertEqual(exact,[[i+d,j+d] for d in (0,14,28) for i,j in ((28,33),(33,34),(34,35),(35,36))])
        self.assertEqual(len(slots),21)
        self.assertEqual(self.rows[67]["short_indices"],[67,69])
        self.assertEqual(self.rows[70]["short_indices"],[68,70])
        self.assertNotEqual(self.rows[67]["input_trace"],self.rows[69]["input_trace"])

    def test_separate_forks_and_regional_decline(self):
        refs = [(i,r["reply_reference"]) for i,r in enumerate(self.rows) if r["reply_reference"]]
        self.assertEqual(Counter(ref["source"] for _,ref in refs),
                         {audit.debits.NAME:30,audit.decisions.NAME:8,audit.regional.NAME:1})
        self.assertEqual([(i,v["position"]) for i,v in refs if v["source"] == audit.decisions.NAME],
                         [(i,["trials",j]) for i,j in zip((4,21,67,68,69,70,72,73),(0,1,54,55,56,57,61,62))])
        self.assertEqual([(i,v["position"]) for i,v in refs if v["source"] == audit.debits.NAME],
                         [(23+j+4*(j//10),["entries",j]) for j in range(30)])
        for i,ref in refs:
            if i == 71:
                self.assertEqual(ref["scope"],"decline_only")
                self.assertEqual(ref["position"],["observations","offers35","223","both"])
                self.assertEqual(self.rows[i]["controls"]["short"]["position"][-1],"left")
                self.assertIsNone(ref["stop"])
            else:
                self.assertEqual((ref["scope"],ref["stop"]),("confirmation_stop",audit.decisions.TEAM))
        self.assertIsNone(self.rows[74]["reply_reference"])

    def test_shared_interruption_and_gap(self):
        for i in (65,66):
            row = self.rows[i]
            self.assertEqual(row["primary_indices"],[65,66])
            self.assertEqual(row["controls"]["primary"]["position"],["controls",4])
            self.assertEqual(row["controls"]["short"]["position"],["controls",0])
            self.assertEqual(row["short_target"]["type"],"REQUEST")
            self.assertIsNone(row["selected"])
            self.assertIsNone(row["reply_reference"])
        self.assertEqual(self.rows[65]["trace_sha256"],self.rows[66]["trace_sha256"])
        self.assertNotEqual(self.rows[65]["section"],self.rows[66]["section"])
        for i,ordinal in ((15,3),(16,4)):
            self.assertEqual(self.rows[i]["physical_selected"],[ordinal+1,1])
            self.assertEqual(self.rows[i]["selected"],[ordinal,1])
            with self.assertRaises(ValueError):
                audit.openings._check_window(audit._key(self.raw[i]),dict(self.raw[i],physical_selected=[ordinal,1]))

    def test_reject_wrong_actor_roster_slot_or_decision(self):
        cases = deepcopy(self.raw)
        cases[28]["roster"].pop()
        with self.assertRaises(ValueError):
            list(audit._debit_refs(cases,self.files[audit.debits.NAME]))
        doc, records = audit.decisions.collect()
        for key, value in (("input",self.raw[68]["input"]),("roster",self.raw[69]["roster"])):
            cases = {audit._key(r):r for r in self.raw}
            cases[audit._key(self.raw[67])] = dict(self.raw[67], **{key:value})
            with self.subTest(field=key), self.assertRaises(ValueError):
                list(audit._service_refs(cases,doc,records))
        region = deepcopy(self.files[audit.regional.NAME])
        teams = region["roster_inputs"]["223"]
        teams["both"] = teams["reverse"]
        with self.assertRaises(ValueError):
            audit._regional(self.raw[71],region)
        controls = deepcopy(self.files[audit.switches.NAME]["controls"])
        controls[4]["scan"][2] = [1]
        with self.assertRaises(ValueError):
            audit._names(self.raw[66],controls)

    def test_reject_different_short_observation_or_roster(self):
        blocks = {(b["script_path"],b["script_block_ordinal"]):b for b in audit.frozen_catalogue()["source_event_blocks"]}
        pos = {audit._key(r):i for i,r in enumerate(self.raw)}
        for field,value in (("short",dict(self.raw[28]["short"],reads=0)),("roster",self.raw[33]["roster"])):
            bad = dict(self.raw[28], **{field:value})
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit._target(bad,self.raw,pos,blocks)

    def test_query_is_by_primary_position_and_isolated(self):
        for value in (True,0.0,"4",-1,75):
            with self.assertRaises(ValueError):
                audit.report(index=value)
        audit.report(index=65)["short_indices"].clear()
        self.assertEqual(audit.report(index=65)["short_indices"],[65,66])


if __name__ == "__main__":
    unittest.main()
