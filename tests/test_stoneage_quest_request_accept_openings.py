from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_accept_openings as audit


class AcceptOpenings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.collect()
        _,table = audit.index.collect()
        cls.targets = audit._targets(table)
        cls.states = cls.doc["inputs"]
        cls.rows = cls.doc["openings"]
        cls.vectors = list(audit._vectors(cls.targets,cls.states))

    def test_all_sections_have_a_witness(self):
        self.assertEqual(self.doc["summary"],dict(sections=134,numbers=41,groups=158,observed=135,
                                                  ordinary=62,roster=3,stations=70))
        direct = {(p,i,j) for p,i,j,_ in self.vectors}
        offer = set(audit._roster_cases(self.targets))
        self.assertEqual(len(offer),3)
        self.assertFalse(direct&offer)
        self.assertEqual({(p,i) for p,i,j in direct|offer},set(self.targets))
        self.assertEqual(audit.digest(sorted(direct|offer)),self.doc["groups_sha256"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_openings_do_not_certify_replies(self):
        self.assertEqual(len(self.rows),178)
        self.assertEqual(Counter(tuple(r[1]) for r in self.rows),{(0,12,235):174,(0,32,235):4})
        self.assertEqual(audit.digest(self.rows),"a365f24208da1110cd9af7b886c50eae7959f1bf3674e621ce7660b9664dac0a")
        self.assertEqual(audit.digest(self.states),"f4ddd51e4dde86f4b2d5688dfec36f90b855499a60369df6537c93178cb82177")
        for (p,i,j,s),row in zip(self.vectors,self.rows,strict=True):
            self.assertEqual(row[0],[i,j])
            if self.targets[p,i]["number"]==4 and 2417 in s.ids:
                self.assertEqual(s.ids.count(2417),15)
        self.assertTrue(any(len(s.ids)==15 for p,i,j,s in self.vectors))

    def test_every_station_and_both_orders(self):
        evidence = {}
        for (p,i,j,s),row in zip(self.vectors,self.rows,strict=True):
            if self.targets[p,i]["number"]==28:
                evidence[p,s.ids] = row
        for site in range(1,24):
            p = audit.stations.PATHS[site]
            a,_ = audit.stations._material(site)
            for ids,expected in (((),2),((a,),0),((a+1,),1),((a,a+1),0),((a+1,a),0)):
                selected,_,checks,_ = evidence[p,ids]
                self.assertEqual(selected,[expected,1])
                self.assertEqual(2 in checks,not ids)
        self.assertEqual(set(map(tuple,self.doc["masked"])),
                         {(audit.stations.PATHS[k],2,2) for k in range(1,24)})
        self.assertEqual(self.doc["priority"],dict(second_only=23,both=23,first_only=23,neither=46))

    def test_missing_or_false_witness_fails(self):
        for changed in (self.rows[:-1],self.rows+self.rows[:1]):
            with self.assertRaises(ValueError):
                audit._package(self.targets,self.states,changed)
        for row,part,value in ((62,0,[2,2]),(0,1,[0,1,231]),(63,2,[2,0]),(0,3,[False])):
            bad = deepcopy(self.rows)
            bad[row][part] = value
            with self.assertRaises(ValueError):
                audit._package(self.targets,self.states,bad)

    def test_cannot_forge_success_or_change_inventory(self):
        for field in ("masked","limits","inputs"):
            bad = deepcopy(self.doc)
            if field=="masked":
                bad[field].pop()
            elif field=="limits":
                bad[field]["all_confirmed"]=True
            else:
                bad[field][0][0].append(2479)
            with patch.object(audit,"_load",return_value=bad), self.assertRaises(ValueError):
                audit.collect()

    def test_wrong_roster_owner_rejected(self):
        targets = deepcopy(self.targets)
        targets[audit.ROSTER[35]]["number"] = 15
        with self.assertRaises(ValueError):
            list(audit._roster_cases(targets))


if __name__ == "__main__":
    unittest.main()
