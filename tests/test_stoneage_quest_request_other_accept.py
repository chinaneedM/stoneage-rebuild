from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_other_accept as audit


class OtherAccept(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.collect()
        _,table = audit.index.collect()
        cls.targets = audit._targets(table)
        cls.terms = audit._terms_for(cls.targets,cls.doc["supplements"])
        cls.rows = {(p,tag):row for (p,i,j,tag),row in zip(cls.doc["cases"],cls.doc["observations"],strict=True)}
        cls.inputs = {(p,tag):(s,pets) for p,tag,s,pets in audit._cases(cls.terms)}

    def test_one_witness_per_owner(self):
        self.assertEqual(self.doc["summary"],dict(numbers=7,sections=10,groups=10,opened=10,prior_overlap=5,
            cases=57,inversions=30,outcomes=dict(declined=14,redirect=6,unmatched=1,_rand=33,early_write_guard=3)))
        self.assertEqual(len(self.rows),57)
        self.assertEqual(set(self.rows),set(self.inputs))
        self.assertEqual(Counter(t["number"] for t in self.targets.values()),
                         {12:1,22:1,47:1,53:1,55:2,56:2,57:2})
        self.assertEqual(len({tuple(t["owners"][0]) for t in self.targets.values()}),10)
        for p,t in self.targets.items():
            row = self.rows[p,"full"]
            self.assertEqual(row["selected"],[t["ordinal"],1])
            self.assertEqual(row["headers"],[[0,12,235]])
            self.assertIs(row["declined"],True)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_invert_exactly_one_term(self):
        for p,terms in self.terms.items():
            for i in range(len(terms)):
                state,pets = self.inputs[p,f"miss-{i}"]
                for k,term in enumerate(terms):
                    if term[0]=="PET":
                        passed = (term[3],0,term[2]) in pets
                    else:
                        passed, = audit.qa._truth([term],state,0)
                    self.assertEqual(passed,i!=k)
                row = self.rows[p,f"miss-{i}"]
                self.assertFalse(row["declined"])
                self.assertNotEqual(row["selected"],self.rows[p,"full"]["selected"])

    def test_material_declaration_does_not_open_target(self):
        self.assertEqual(self.rows[audit.MATERIAL,"declared"]["selected"],[7,1])
        self.assertEqual(self.rows[audit.MATERIAL,"union"],self.rows[audit.MATERIAL,"full"])
        s,_ = self.inputs[audit.MATERIAL,"declared"]
        other,_ = self.inputs[audit.MATERIAL,"full"]
        self.assertEqual(set(s.ids)&set(other.ids),{2701})
        self.assertFalse(self.doc["limits"]["material_debit"])

    def test_team_level_guard_and_fifth_slot(self):
        for p,n in audit.TEAM.items():
            guard = self.rows[p,"below"]
            self.assertEqual(guard["ops"],[["take",n]])
            self.assertEqual(guard["stop"],"early_write_guard")
            self.assertNotIn("selected",guard)
            self.assertNotIn("headers",guard)
            self.assertEqual(self.rows[p,"fifth"]["reads"][-3:],[[4,53],[4,67],[4,8]])
            self.assertTrue(self.rows[p,"fifth"]["declined"])
            for tag in ("above","different","opaque"):
                self.assertEqual(self.rows[p,tag]["stop"],"_rand")
            self.assertNotIn([0,8],self.rows[p,"opaque"]["reads"])

    def test_wrong_owner_or_order_fails(self):
        for field,value in (("ordinal",True),("number",66),("owners",[])):
            targets = deepcopy(self.targets)
            targets["poru/mary04"][field] = value
            with self.assertRaises(ValueError):
                audit._targets(targets.values())
        broken = deepcopy(self.doc["supplements"])
        broken[audit.QUIZ].reverse()
        with self.assertRaises(ValueError):
            audit._terms_for(self.targets,broken)

    def test_guard_and_observation_tampering(self):
        for p,tag,key,value in (("poru/team02","below","ops",[]),("poru/team03","below","declined",True),
                                ("poru/team01","fifth","reads",[]),(audit.MATERIAL,"full","selected",[False,1]),
                                (audit.QUIZ,"full","declined",1),(audit.QUIZ,"full","checks",[1,1])):
            with self.assertRaises(ValueError):
                audit._check(p,tag,{**self.rows[p,tag],key:value})

    def test_wrong_prior_state_fails(self):
        full = {p:(self.inputs[p,"full"][0],self.rows[p,"full"]) for p in self.targets}
        for path in (audit.quartet.PATHS[12],audit.divergent.PATHS[4],"poru/mary06"):
            changed = dict(full)
            changed[path] = (self.inputs[audit.QUIZ,"full"][0],full[path][1])
            with self.assertRaises(ValueError):
                audit._previous(changed)

    def test_receipt_cannot_change_scope(self):
        for field in ("observations","limits","cases"):
            doc = deepcopy(self.doc)
            if field=="limits":
                doc[field]["confirmed"] = True
            else:
                doc[field].pop()
            with patch.object(audit,"_load",return_value=doc), self.assertRaises(ValueError):
                audit.collect()


if __name__=="__main__":
    unittest.main()
