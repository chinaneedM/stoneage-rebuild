"""Check distinct special controls, independent replies and level differences."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_special_links as audit


class MessageSpecialLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]:r for r in cls.doc["entries"]}
        cls.raw = audit.special.report()["entries"]
        cls.blocks = {(b["script_path"],b["script_block_ordinal"]):b
                      for b in audit.frozen_catalogue()["source_event_blocks"]}
        cls.windows = audit._windows()
        cls.requests = dict(audit._requests())
        cls.route = audit.routes.load_report()["observation"]["interlock"]
        cls.replies = dict(audit._routes(cls.route))

    def test_addresses_and_scope(self):
        self.assertEqual(list(self.rows),[*range(12,18),19,20,21,22])
        self.assertEqual(self.doc["summary"],dict(groups=10,sections=9,item_sets=6,item_selection_changed=3,
            empty=dict(redirected=8,no_match=2),empty_reasserted=4,comparisons=21,same_input=5,
            level_differences=5,end_combinations=4,independent_replies=2))
        self.assertEqual(self.doc["sha256"],audit.digest([self.doc["entries"],self.doc["end_matrix"]]))
        self.assertEqual(self.doc["sha256"],"bc7c674544dc6730d919c8b602d77ea3009dacc09d431b089854a22115fee32e")
        self.assertFalse(any(self.doc["limits"].values()))
        for i,r in self.rows.items():
            for row,raw,path in ((r,self.raw[i],["entries",i]),(r["empty"],self.raw[i]["empty"],["entries",i,"empty"])):
                self.assertEqual(row["position"],path)
                self.assertEqual(row["trace"],audit.digest(raw))
                self.assertEqual(row["trace_sha256"],raw["trace_sha256"])
                self.assertIsNone(row["post"])
                self.assertNotIn("replies",row)
                self.assertEqual(row["before"],r["before"])

    def test_item_roster_and_flag_differences(self):
        for i in range(12,18):
            r = self.rows[i]
            witnesses = r["comparisons"]
            self.assertEqual([w["position"][1] for w in witnesses],
                             [[66],[69],[648],[663,72,75],[667,76,79],[671,672,44]][i-12])
            self.assertEqual(witnesses[0]["before"],[[],*r["before"][1:]])
            self.assertEqual(witnesses[0]["selected"]==r["empty"]["selected"],i<15)
            self.assertEqual([w["differences"] for w in witnesses],[["slots"]] if i<15 else [["slots"],["slots"],[]])
            self.assertTrue(all(w["compared_to"]["position"]==r["empty"]["position"] for w in witnesses))
            self.assertNotEqual(r["selected"],r["empty"]["selected"])
            self.assertEqual(r["ops"],[])
            self.assertEqual(r["empty"]["roster"],[])
            if i>=15:
                self.assertEqual(witnesses[-1]["selected"],r["empty"]["selected"])
                self.assertEqual(witnesses[-1]["before"],r["before"])
                self.assertEqual(witnesses[-1]["roster"],[])
            if i not in (14,17):
                last = witnesses[-1]
                self.assertEqual(last["early_change"][0],r["empty"]["ops"])
                self.assertEqual(last["post"],last["before"])
                self.assertIn(last["selected_number"],last["before"][1])

    def test_silent_selection_and_offer_do_not_borrow_results(self):
        silent,offer = self.rows[19],self.rows[20]
        self.assertEqual(silent["selected"],[4,1])
        self.assertIsNone(silent["header"])
        self.assertEqual(silent["stop"],"return")
        self.assertEqual(offer["selected"],[1,1])
        self.assertEqual((offer["selected_type"],offer["selected_number"]),("ACCEPT",16))
        self.assertNotEqual(offer["selected_section"],offer["section"])
        self.assertEqual([w["position"] for w in offer["comparisons"]],[
            ["observations","16","offers","above"],["trials",53],["records","16","order_0"]])
        for row,anchor,level in ((silent,silent["empty"],15),(offer,offer,16)):
            self.assertEqual(row["empty"]["stop"],"_rand")
            self.assertEqual(row["before"][3],1)
            for w in row["comparisons"]:
                self.assertEqual(w["before"][3],level)
                self.assertEqual(w["differences"],["level"])
                self.assertEqual(w["compared_to"]["position"],anchor["position"])
                self.assertFalse(w["same_input"])
                self.assertEqual(w["roster"],anchor["roster"])
        self.assertIsNone(offer["comparisons"][0]["stop"])

    def test_end_matrix_and_independent_replies(self):
        a,b,c,d = self.doc["end_matrix"]
        self.assertEqual([r["end"] for r in (a,b,c,d)],[[],[4],[42],[4,42]])
        self.assertEqual([r["selected"] for r in (a,b,c,d)],[[4,1],[3,1],[2,1],[2,1]])
        self.assertEqual([w["position"] for w in a["openings"]],
                         [["entries",22,"empty"],["indices",732],["observations",258]])
        self.assertEqual(a["reply"]["position"],["observation","interlock","controls","no-4-0"])
        self.assertEqual(a["reply"]["replies"],[4])
        self.assertEqual(a["reply"]["post"],a["before"])
        self.assertEqual(b["reply"]["position"],["observation","interlock","main",0])
        self.assertEqual(b["reply"]["replies"],[4,1])
        self.assertEqual(b["reply"]["changes"],[[1,[["take",41]]]])
        self.assertEqual(b["reply"]["post"],[[],[41],[4],1,20])
        self.assertIsNone(c["reply"])
        self.assertIsNone(d["reply"])
        self.assertEqual(self.rows[21]["comparisons"][1]["differences"],["end","field17"])

    def test_reject_wrong_slot_group_or_empty_result(self):
        for key,patch in ((("ordinary",663),dict(position=["indices",667])),
                          (("flag",72),dict(selected=[8,1])),(("flag",75),dict(early_change=None)),
                          (("alternate",44),dict(roster=self.rows[17]["roster"])),
                          (("ordinary",648),dict(before=self.rows[14]["before"]))):
            windows = deepcopy(self.windows)
            windows[key].update(patch)
            with self.subTest(key=key),self.assertRaises(ValueError):
                audit._join(self.raw,windows,self.requests,self.replies,self.blocks)
        for patch in (dict(post=self.rows[15]["before"]),dict(ops=[]),dict(selected=[7,1])):
            raw = deepcopy(self.raw[15])
            raw["empty"].update(patch)
            with self.assertRaises(ValueError):
                audit._special(15,raw,self.blocks)

    def test_reject_borrowed_level_or_route_reply(self):
        changed = deepcopy(self.requests)
        changed[254]["before"] = self.rows[19]["before"]
        with self.assertRaises(ValueError):
            audit._join(self.raw,self.windows,changed,self.replies,self.blocks)
        route = deepcopy(self.route)
        route["controls"]["no-4-0"]["replies"] = [4,1]
        with self.assertRaises(ValueError):
            dict(audit._routes(route))
        route = deepcopy(self.route)
        route["main"][0]["post"][1] = []
        with self.assertRaises(ValueError):
            dict(audit._routes(route))
        swapped = dict(self.replies,main=self.replies["missing-2735"])
        with self.assertRaises(ValueError):
            audit._join(self.raw,self.windows,self.requests,swapped,self.blocks)

    def test_sparse_lookup_and_copy(self):
        for x in (False,12.0,11,18,23):
            with self.assertRaises(ValueError):
                audit.report(index=x)
        audit.report(index=19)["empty"]["selected"].clear()
        self.assertEqual(audit.report(index=19),self.rows[19])


if __name__ == "__main__":
    unittest.main()
