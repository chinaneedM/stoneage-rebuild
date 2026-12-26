from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_message_alternates as audit


class OrdinaryAlternates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.targets,cls.base = audit._original()
        cls.rows = {(r["script"],r["ordinal"],r["group"]):r for r in cls.doc["entries"]}
        cls.cases = list(audit._cases(cls.base,cls.doc["supplements"]))
        cls.observations = audit.first.long._expand(cls.doc)

    def test_exact_denominator_and_independent_identity(self):
        self.assertEqual(len(self.doc["entries"]),52)
        self.assertEqual(set(self.rows),set(self.base))
        self.assertEqual(self.doc["summary"]["outcomes"],dict(selected=47,redirected=5))
        self.assertEqual(self.doc["summary"]["inputs"],49)
        self.assertEqual(sum(r["supplemented"] for r in self.rows.values()),48)
        self.assertEqual(self.doc["summary"]["selected_without_header"],13)
        self.assertFalse(any(self.doc["limits"].values()))
        for key,r in self.rows.items():
            old,_ = self.base[key]
            self.assertEqual(old["status"],"redirected")
            self.assertEqual(r["section"],old["section"])
            self.assertEqual(r["previous_selected"],old["selected"])
            self.assertEqual(r["previous_header"],old["header"])
            self.assertEqual(r["previous_effect"],old["effect"])
            if r["status"]=="selected":
                self.assertEqual(r["selected"],list(key[1:]))
                self.assertIsNone(r["effect"])

    def test_physical_block_has_no_logical_owner(self):
        row = self.rows[(*audit.first.EXTRA,1)]
        self.assertEqual(row["control"],"active64")
        self.assertEqual(row["previous_physical"],[2,1])
        self.assertEqual(row["physical_selected"],[2,1])
        self.assertIsNone(row["selected"])
        self.assertEqual(row["status"],"redirected")
        self.assertEqual(row["header"],[0,4,231])

    def test_contained_literals_leave_prior_redirects(self):
        untouched = [r for r in self.rows.values() if not r["supplemented"]]
        self.assertEqual(len(untouched),4)
        for r in untouched:
            self.assertEqual(r["status"],"redirected")
            self.assertEqual(r["control"],"contained")
            self.assertEqual(r["selected"],r["previous_selected"])

    def test_zero_level_separate_from_flag_control(self):
        self.assertEqual(sum(r["control"]=="level0" for r in self.rows.values()),7)
        self.assertEqual(sum(r["control"]=="level11" for r in self.rows.values()),5)
        row = self.rows[(*audit.THREE,2)]
        self.assertEqual((row["control"],row["selected"]),("level0",[2,2]))
        other, = row["other_controls"]
        self.assertEqual((other["control"],other["selected"]),("end3",[2,1]))
        self.assertEqual(other["status"],"redirected")
        self.assertFalse(self.doc["limits"]["player_level_zero_established"])

    def test_exclusions_do_not_erase_an_earlier_credit(self):
        team = self.rows[(*audit.TEAM,1)]
        self.assertEqual(team["previous_effect"][2:4],[[18556],[6]])
        self.assertEqual(team["status"],"selected")
        self.assertIsNone(team["effect"])
        self.assertEqual(Counter(tag for _,tag,_ in self.cases),
                         dict(exclusion=33,level11=5,level0=7,end7=1,end3=1,end160=1,active64=1,contained=4))
        for key,tag,state in self.cases:
            if key[:2]==audit.TEAM:
                self.assertEqual(state.ids,(18554,18555,18556))
            if key[:2]==("king/event69_7",3):
                self.assertEqual(state.ids[-1],19624)

    def test_bad_physical_identity_or_missing_observation(self):
        args = self.targets,self.base,self.doc["supplements"]
        with self.assertRaises(ValueError):
            audit._package(*args,"0"*64,self.observations)
        with self.assertRaises(ValueError):
            audit._package(*args,self.doc["extra_physical_sha256"],self.observations[:-1])
        measured = [k for k,_,s in self.cases if s is not None]
        rows = deepcopy(self.observations)
        row = rows[measured.index((*audit.first.EXTRA,1))]
        row[0] = [3 if n==2 else n for n in row[0]]
        with self.assertRaises(ValueError):
            audit._package(*args,self.doc["extra_physical_sha256"],rows)

    def test_wrong_levels_or_promoted_limits_rejected(self):
        doc = deepcopy(self.doc)
        del doc["entries"]
        doc["limits"]["player_level_zero_established"] = True
        with patch.object(audit,"_load",return_value=doc),self.assertRaises(ValueError):
            audit.collect()
        supplement = deepcopy(doc["supplements"])
        group = next(g for g in supplement if g[0][0][1]=="<")
        group[0][0][2] = 12
        with self.assertRaises(ValueError):
            list(audit._cases(self.base,supplement))


if __name__=="__main__":
    unittest.main()
