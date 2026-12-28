"""Source positions, measured effects and independent opening controls."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_debit_details as audit


class MessageDebitDetails(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]:r for r in cls.doc["entries"]}
        cls.receipt = audit.messages.load_report()
        cls.blocks = audit.messages._catalogue()
        cls.catalogue = {(b["script_path"],b["script_block_ordinal"]):b
                         for b in audit.frozen_catalogue()["source_event_blocks"]}
        cls.cases = list(audit.messages._cases(cls.blocks,cls.receipt["conditions"]))
        cls.controls = audit._controls()

    def test_original_indices_and_outcomes(self):
        self.assertEqual(list(self.rows),[5,6,7,8,33,34,*range(71,95)])
        self.assertEqual(self.doc["sha256"],audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"],"ace7a5771d73ae7f64dd8d33bfafcec9c706552531ac251c574f92fa3f3cf6ac")
        self.assertEqual(self.doc["summary"],dict(openings=30,primary=9,controls=21,sections=8,
            statuses=dict(removed=19,retained=2,incomplete=2,service=4,alternate=1,already_held=2),
            redirected=3,removed=125,requested=4,added=2,same_prior_post=2,distinct_addresses=12,
            comparisons=dict(same_input=3,different_input=3,same_post_input=48)))
        self.assertFalse(any(self.doc["limits"].values()))
        for i,r in self.rows.items():
            self.assertEqual((r["position"],r["trace"]),(["openings",i],audit.digest(self.receipt["openings"][i])))
            self.assertEqual((r["number"],r["selected_number"]),(-1,-1))
            self.assertEqual(r["selected"],[r["checks"][-1],r["groups"][-1]])
            self.assertEqual(r["declaration"]["section"],r["section"])

    def test_condition_declaration_and_slot_order(self):
        r = self.rows[74]
        self.assertEqual([v[2] for v in r["conditions"][0][1:]],[2452,2440,2441,2442,2400])
        self.assertEqual(r["declaration"]["terms"],[[v,1] for v in (2452,2440,2400,2441,2442)])
        self.assertEqual([v for s,v in r["retained"]],[2400,2440,2441,2442,2452])
        for i,item,slot,fields in ((5,19292,6,["GetItem","DelItem"]),(74,19563,10,["DelItem","GetItem"])):
            base,held,full = (self.rows[n] for n in range(i,i+3))
            self.assertEqual([w["field"] for w in base["declaration"]["transfers"]],fields)
            self.assertEqual(base["added"],[[slot,item]])
            self.assertEqual(full["added"],[])
            self.assertEqual(full["before"],full["post"])
            for w in (base,full):
                self.assertEqual(w["requested"],[item])
                self.assertEqual(w["ops"],[["create"],["insert"]])
                self.assertEqual(w["retained"],w["before"][0])
            self.assertEqual(held["before"],base["post"])
            self.assertEqual(held["matches_prior_post"],base["position"])
            self.assertEqual(held["ops"],[])
        self.assertEqual(self.rows[6]["true_groups"],[])
        self.assertTrue(self.rows[6]["target_checked"])
        self.assertEqual(self.rows[6]["selected"],[7,13])
        self.assertEqual(self.rows[75]["true_groups"],[1])
        self.assertFalse(self.rows[75]["target_checked"])
        self.assertEqual(self.rows[75]["selected"],[0,1])

    def test_stops_have_no_inferred_inventory(self):
        for i in (33,34,71,72):
            r = self.rows[i]
            self.assertEqual(r["stop"],audit.messages.STOP)
            for field in ("requested","ops","post","header","cleared","removed","retained","inserted","added"):
                self.assertIsNone(r[field])
        self.assertEqual(len({self.rows[i]["trace"] for i in (33,34,71)}),1)
        self.assertEqual(self.rows[71]["before"],self.rows[73]["before"])
        self.assertEqual(self.rows[73]["same_actor_other_script"]["position"],["openings",71])
        self.assertEqual(self.rows[34]["same_actor_other_script"]["position"],["indices",489])
        self.assertEqual(self.rows[73]["comparisons"][0]["position"],["indices",1037])
        self.assertFalse(self.rows[73]["target_checked"])
        self.assertEqual(self.rows[73]["ops"],[])

    def test_cleared_positions_and_control_addresses(self):
        for i in range(77,92):
            r = self.rows[i]
            self.assertEqual(r["cleared"],list(range(5,6+i-77)))
            self.assertEqual(r["post"],[[],[],[],1,20])
            self.assertEqual([w["position"] for w in r["comparisons"]],[["observations",276],["indices",1041],
                              ["observation","controls","no-prerequisite"]])
            self.assertTrue(all(w["relation"]=="same_post_input" for w in r["comparisons"]))
            self.assertNotIn("replies",r)
        self.assertEqual(self.rows[92]["removed"],[[6,2603],[8,2603]])
        self.assertEqual(self.rows[92]["retained"],[[5,2479],[7,2479]])
        self.assertEqual(self.rows[92]["comparisons"],[])
        self.assertEqual(self.rows[93]["true_groups"],[1,2])
        self.assertEqual(self.rows[94]["true_groups"],[2])
        self.assertEqual(self.rows[94]["before"][3],0)
        self.assertEqual(self.rows[94]["comparisons"],[])
        self.assertEqual([w["position"] for w in self.rows[8]["comparisons"]],[
                         ["observations",138],["repeat_openings",3],["observations",136],["repeat_openings",2]])

    def test_reject_invented_callback_shifted_check_or_compaction(self):
        for i,patch in ((33,dict(post=[])),(6,dict(checks=[7,7],groups=[13,13])),
                        (73,dict(groups=[2,2])),(76,dict(inserted=[20])),(92,dict(cleared=[5,6])),
                        (92,dict(post=[[[5,2479],[6,2479]],[],[],1,20])),(94,dict(groups=[1,1]))):
            key = self.cases[i][0]
            raw = dict(self.receipt["openings"][i],**patch)
            with self.subTest(index=i,patch=patch),self.assertRaises(ValueError):
                audit._observe(i,self.cases[i],raw,self.receipt["conditions"][key],self.blocks[key],
                               self.catalogue,self.rows[i]["declaration"])

    def test_reject_reordered_transfers(self):
        d = deepcopy(self.rows[5]["declaration"])
        d["transfers"].reverse()
        key = self.cases[5][0]
        with self.assertRaises(ValueError):
            audit._observe(5,self.cases[5],self.receipt["openings"][5],self.receipt["conditions"][key],
                           self.blocks[key],self.catalogue,d)

    def test_reject_matching_trace_or_actor_without_source(self):
        for key,patch in ((1037,dict(script=self.rows[71]["script"])),(1039,dict(before=self.rows[75]["before"])),
                          (138,dict(early_change=None)),(3,dict(position=["observations",138])),
                          (276,dict(selected=[5,True])),
                          ("long",dict(before=self.rows[6]["before"])),(279,dict(before=self.rows[94]["post"]))):
            controls = deepcopy(self.controls)
            controls[key].update(patch)
            with self.subTest(key=key),self.assertRaises(ValueError):
                audit._join(deepcopy(self.rows),controls,self.catalogue)

    def test_sparse_query_isolation(self):
        for value in (True,5.0,0,9,35,70,95):
            with self.assertRaises(ValueError):
                audit.report(index=value)
        audit.report(index=92)["post"][0].clear()
        self.assertEqual(audit.report(index=92),self.rows[92])


if __name__ == "__main__":
    unittest.main()
