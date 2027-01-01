import unittest

from tools import stoneage_quest_redirect_evidence as audit


class RedirectGuard(unittest.TestCase):
    def setUp(self):
        self.target=dict(script="unit",role="ACCEPT",number=-1,ordinal=2,section="missed",
                         groups=[dict(group=1,status="redirected")])
        self.actual=dict(self.target,section="observed",ordinal=1,groups=[dict(group=1,status="returned")])
        self.change=dict(script="unit",ordinal=2,section="missed",group=1,status="returned",
                         actual=7,selected=[1,1],selected_section="observed",index=10)

    def test_keep_actual_evidence_separate(self):
        source=[self.target,self.actual]
        after=audit._overlay(source,[self.change],[])
        self.assertEqual(after[0]["groups"][0]["status"],"redirected")
        self.assertNotIn("alternative",source[0]["groups"][0])
        self.assertEqual(after[1],source[1])
        self.assertEqual(after[0]["groups"][0]["alternative"]["index"],10)

    def test_unrelated_target_or_duplicate_is_rejected(self):
        source=[self.target,self.actual]
        for bad in ([dict(self.change,selected_section="missed")],[dict(self.change,status="service_stop")],
                    [self.change,self.change]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit._overlay(source,bad,[])


class RedirectEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]:r for r in cls.doc["redirects"]}

    def test_scope_and_sources(self):
        s = self.doc["summary"]
        self.assertEqual((s["redirects"],s["targets"],s["teams"]),(16,13,2))
        self.assertEqual(s["sources"],dict(ordinary=3,transfer=3,redirect=10))
        self.assertEqual(s["outcomes"],dict(returned=13,service_stop=3))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.rows[66]["before"],[[],[29,30],[4],1,20])
        for i in (106,117,128):
            self.assertEqual(self.rows[i]["status"],"service_stop")
            self.assertNotIn("effects",self.rows[i])

    def test_actual_quantities_are_not_interchangeable(self):
        for first in (350,360,370):
            a,b,c = (self.rows[first+k] for k in (0,1,4))
            self.assertEqual(a["actual"],b["actual"])
            self.assertNotEqual(a["actual"],c["actual"])
            self.assertEqual([len(r["before"][0]) for r in (a,b,c)],[12,13,10])
            self.assertNotEqual(a["confirm"],b["confirm"])

    def test_full_bag_partial_insertion(self):
        for first,item in ((350,2472),(360,2473),(370,2474)):
            room = self.rows[first]["effects"]
            full = self.rows[first+1]["effects"]
            self.assertEqual(room["requested"],full["requested"])
            self.assertEqual(room["added"],[[17,item],[18,item],[19,item]])
            self.assertEqual(full["added"],[[18,item],[19,item]])
            self.assertEqual(full["unfilled"],[item])
            self.assertFalse(full["removed"])
        self.assertEqual([len(self.rows[i]["effects"]["removed"]) for i in (354,364,374)],[10,10,0])

    def test_unpaired_authority(self):
        self.assertEqual([(r["index"],r["number"],r["ordinal"]) for r in self.doc["teams"]],
                         [(17,55,5),(27,56,3)])
        for r in self.doc["teams"]:
            self.assertEqual(r["stop"],audit.other.decisions.TEAM)
            self.assertEqual(r["page_turns"],int(r["number"]==55))
            self.assertNotIn("post",r)
        acc=self.doc["coverage"]["ACCEPT"]
        self.assertEqual((acc["groups"],acc["changed"]),(654,337))
        self.assertEqual(acc["current"],dict(returned=367,service_stop=241,masked=23,
                         redirected=16,before_open=2,observer_stop=1,notice=4))
