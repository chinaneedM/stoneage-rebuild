from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_priority as audit


class MessagePriority(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.relations = cls.doc["relations"]
        cls.controls = cls.doc["controls"]
        _,cls.entries = audit.long.collect()
        _,messages = audit.long.index.collect()
        cls.table = {(r["script"],r["ordinal"]):r for r in messages}
        _,cls.prior = audit.long.index._sources(audit.frozen_catalogue())

    def test_all_prior_redirects_remain_in_denominator(self):
        self.assertEqual(self.doc["long_blob"],audit.long.BLOB)
        self.assertEqual(Counter(r["status"] for r in self.entries),dict(selected=471,redirected=315))
        original = {(r["script"],r["ordinal"],r["group"]) for r in self.entries if r["reason"]=="other_section"}
        self.assertEqual({(r["script"],r["ordinal"],r["group"]) for r in self.relations},original)
        self.assertEqual(len(self.relations),307)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_twenty_sections_with_no_prior_hit(self):
        subset = [r for r in self.relations if r["no_prior_hit"]]
        per_section = Counter((r["script"],r["ordinal"]) for r in subset)
        self.assertEqual(len(per_section),20)
        self.assertEqual(set(per_section.values()),{13})
        self.assertEqual(Counter(r["relation"] for r in subset),dict(identical=239,additional_end=21))
        self.assertEqual(Counter(r["relation"] for r in self.relations),dict(identical=274,additional_end=33))
        for r in self.relations:
            p,i,j = r["script"],r["ordinal"],r["group"]
            k,g = r["selected"]
            self.assertLess(k,i)
            earlier = audit._terms(self.prior[p,k][1])[g-1]
            current = audit._terms(self.prior[p,i][1])[j-1]
            self.assertTrue(all(t in current for t in earlier))
            self.assertEqual(r["earlier_section"],self.table[p,k]["section"])

    def test_later_groups_compete_with_an_earlier_offer(self):
        self.assertEqual(len(self.controls),16)
        self.assertEqual(Counter(r["status"] for r in self.controls),dict(selected=4,redirected=12))
        for r in self.controls:
            base,mask = r["base_group"],r["mask"]
            self.assertEqual(r["group"],r["matching_groups"][0])
            if not mask:
                self.assertEqual(r["selected"],[22,base])
                self.assertEqual(r["header"],[0,4,231])
            else:
                self.assertEqual(r["header"],[0,12,235])
                self.assertLess(r["selected"][0],22)
                self.assertEqual(r["selected"][1],1)
                self.assertNotEqual(r["selected_section"],r["section"])
        self.assertEqual({r["group"] for r in self.controls if r["mask"] in (1,3)},set(range(5,13)))

    def test_only_the_earlier_exclusion_items_are_added(self):
        groups = audit._groups(self.prior)
        for base,mask,state,matched in audit._cases(groups):
            self.assertEqual(state.ids[:2],(2588+base,2593))
            self.assertEqual(state.ids[2:],((),(2596,),(2595,),(2595,2596))[mask])
            self.assertFalse(state.now or state.end)
            self.assertEqual(matched[0],base+(0,4,0,8)[mask])

    def test_reject_wrong_owner_and_condition(self):
        entries = deepcopy(self.entries)
        row = next(r for r in entries if r["reason"]=="other_section")
        row["selected"] = [row["ordinal"]+1,1]
        with self.assertRaises(ValueError):
            audit._relations(entries,self.table,self.prior)
        prior = dict(self.prior)
        first = self.relations[0]
        key = first["script"],first["ordinal"]
        prior[key] = prior[key][0],"LV>0"
        with self.assertRaises(ValueError):
            audit._relations(self.entries,self.table,prior)

    def test_no_missing_control_or_false_window(self):
        cases = self.doc["observations"]
        wrong = deepcopy(cases)
        wrong[1][2] = [0,4,231]
        for bad in (cases[:-1],wrong):
            with self.assertRaises(ValueError):
                audit._package(bad)


if __name__=="__main__":
    unittest.main()
