from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_condition_coverage as cond


class Conditions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = cond.load_report()
        cls.refs = cond.request_index()["requests"]
        cls.groups = cond._resolve(cls.refs, cls.doc["supplements"])
        cls.cases = list(cond._cases(cls.groups))
        cls.samples = {(k,j,i): (s,bits,row) for (k,j,i,s,bits),row in
                       zip(cls.cases, cls.doc["observations"], strict=True)}

    def test_group_count_and_exact_source_order(self):
        self.assertEqual(len(self.samples), 296)
        self.assertEqual(len(self.groups), 81)
        self.assertEqual(len(self.doc["supplements"]), 16)
        self.assertEqual(self.doc["groups_sha256"], "aa795d07bc521645560625de00d7e974a7407ee7217e8a7b21673199e0f5a2c7")
        self.assertEqual(self.doc["inputs_sha256"], "ce24c56ee0d70bb73e6f0df67837a221bf25acb8499c1f6e6b6ad85105aa2da1")
        self.assertFalse(any(self.doc["limits"].values()))
        for key, groups in self.groups.items():
            for j, group in enumerate(groups,1):
                state, bits, row = self.samples[key,j,0]
                self.assertTrue(all(cond._truth(group,state,bits)))
                self.assertEqual(row[0], [int(key.rsplit("#",1)[1]),j])
                for i in range(1,len(group)+1):
                    altered, flags, reject = self.samples[key,j,i]
                    self.assertEqual([n for n,v in enumerate(cond._truth(group,altered,flags),1)
                                      if not v], [i])
                    self.assertNotEqual(reject[0], row[0])

    def test_alternatives_and_field_30(self):
        for site, expected in ((21,[2,4,6]), (22,[1,8,9])):
            key = cond.sp.PATHS[site]+"#2"
            self.assertEqual([self.samples[key,j,0][1] for j in (1,2,0)], expected)
            for j in (1,2,0):
                state, _, row = self.samples[key,j,0]
                self.assertTrue(row[3])
                self.assertEqual(state.field17,20)
                self.assertEqual(row[0],[2,j or 1])
        rec = self.doc["second_unnumbered"]
        self.assertEqual(cond.digest(rec), "f336d23246a65a82e09d8a191385bd22979a09073d31eea0365f463241761092")
        self.assertEqual([r["requested"] for _,r in sorted(rec.items()) if r["requested"]],
                         [[2393],[2395],[2603]])
        self.assertEqual(rec["seimu/event/event01_1#4"]["post"][1:],[[],[4,32,33,34],1,20])

    def test_missing_extra_or_renumbered_predicate(self):
        supplements = self.doc["supplements"]
        key = next(iter(supplements))
        for bad in ({}, dict(supplements, more=[]), dict(supplements, **{key:[]})):
            with self.assertRaises(ValueError):
                cond._resolve(self.refs, bad)
        for v in (True,1.0,10000):
            changed = deepcopy(supplements)
            changed[key][0][0][2] = v
            with self.assertRaises(ValueError):
                cond._resolve(self.refs, changed)
        refs = deepcopy(self.refs)
        next(r for r in refs if r["event_number"]==2)["conditions"].reverse()
        with self.assertRaises(ValueError):
            cond._resolve(refs,supplements)

    def test_no_swapping_duplicating_or_promoting_an_opening(self):
        doc = self.doc
        rows = doc["observations"]
        for altered in (rows[:-1], rows + rows[:1], rows[1:]+rows[:1]):
            with self.assertRaises(ValueError):
                cond.verify(dict(doc, observations=altered))
        for label in ("accepted_all","player_write","natural_inputs"):
            with self.assertRaises(ValueError):
                cond.verify(dict(doc, limits=dict(doc["limits"], **{label:True})))
        for key in doc["second_unnumbered"]:
            bad = deepcopy(doc["second_unnumbered"])
            bad[key]["post"][1].append(-1)
            with self.assertRaises(ValueError):
                cond._verify_alternatives(self.refs,self.groups,bad)

    def test_joint_priority_redirects_and_side_effects(self):
        results = Counter()
        for (key,j,i), (_,_,(sel,stop,header,_,delta)) in self.samples.items():
            if not i and not j:
                self.assertEqual(sel, [int(key.rsplit("#",1)[1]),1])
                results["priority"] += 1
            if i:
                if sel == [-1,-1]:
                    results[stop] += 1
                else:
                    self.assertNotEqual(sel[0], int(key.rsplit("#",1)[1]))
                    results["different"] += 1
            if delta:
                self.assertEqual(header, [0,4,231])
                results["early"] += 1
        self.assertEqual(results, {"priority":11, "_rand":114, "return":1, "different":78, "early":3})

    def test_alternate_targets_are_real_and_distinct_from_the_requested_section(self):
        targets = cond._redirects(self.cases,self.doc["observations"])
        self.assertEqual(len(targets),78)
        self.assertEqual(targets[cond.BAIT,1,2],("jaruga/event/bait_01",23,"MESSAGE"))
        for k, n in ((1,2),(2,1)):
            path = "giiru/event/ev28_end"
            self.assertEqual(targets[f"{path}#{k}",1,2],(path,n,"REQUEST"))
        for (source,_,_), (path,ordinal,_) in targets.items():
            self.assertNotEqual(source,f"{path}#{ordinal}")
        bad = deepcopy(self.doc["observations"])
        at = next(i for i,(key,j,n,*_) in enumerate(self.cases) if key==cond.BAIT and n==2)
        bad[at][0] = [999,1]
        with self.assertRaises(ValueError):
            cond._redirects(self.cases,bad)

    def test_repeat_opening_slot_accuracy_and_priority(self):
        seen = self.doc["repeat_openings"]
        self.assertEqual(seen[3], self.samples[cond.BAIT,1,2][2])
        for n, row in enumerate(seen[3:18],1):
            self.assertEqual(row[-1][1], list(range(5,5+n)))
        self.assertEqual(seen[18][-1][-1][0], [[5,2479],[7,2479]])
        self.assertEqual(seen[19][-1][1], [19])
        self.assertEqual(seen[20][-1][-1][0], [[6,2594]])
        self.assertEqual(seen[21][-1][-1][0], [[5,2594]])
        self.assertEqual(seen[22],seen[23])
        self.assertEqual(seen[23][0],[22,1])
        self.assertIsNone(seen[23][-1])
        for i in (3,17,19,20,22):
            altered = deepcopy(seen)
            altered[i][-1] = seen[3][-1] if i==22 else None
            with self.assertRaises(ValueError):
                cond._verify_visits(altered)


if __name__ == "__main__":
    unittest.main()
