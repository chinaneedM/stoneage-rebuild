import unittest

from tools import stoneage_quest_request_cleanup_reissue as audit


class CleanupReissue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()

    def test_full_request_scope_and_related_context(self):
        self.assertEqual(self.doc["summary"]["request_sections"],81)
        self.assertEqual(self.doc["summary"]["request_groups"],92)
        self.assertEqual(self.doc["summary"]["direct_sections"],6)
        self.assertEqual(self.doc["summary"]["related_sections"],9)
        self.assertEqual(self.doc["summary"]["related_groups"],11)

    def test_modes_counted_as_effects_not_new_trials(self):
        rows=self.doc["states"]
        self.assertEqual(len(rows),28)
        self.assertEqual(len({tuple(ref["position"]) for r in rows for ref in r["mode_refs"]}),56)
        self.assertTrue(all({x["ack"] for x in r["mode_refs"]}=={0,1} for r in rows))

    def test_actual_clear_changes_only_retained_end_bit(self):
        for r in self.doc["states"]:
            before,post=r["before"],r["post"]
            self.assertEqual(before[:2]+before[3:],post[:2]+post[3:])
            self.assertEqual(post[2],[n for n in before[2] if n!=r["flag"]] if r["stored"] else before[2])
            self.assertEqual(r["actual_stop"],"_rand" if r["stored"] else "return")

    def test_event2_opposite_request_not_local(self):
        rows=[r for r in self.doc["states"] if r["flag"]==2 and r["stored"]]
        self.assertEqual(len(rows),8)
        for r in rows:
            gain=[v for v in r["changes"] if v["number"]==2 and v["candidate"]==[False,True]]
            self.assertEqual(len(gain),1)
            self.assertNotEqual(gain[0]["script"],r["script"])

    def test_tour_branch_loses_predicate_but_fallback_remains(self):
        for r in self.doc["states"]:
            if r["flag"]!=2:
                continue
            g={v["ordinal"]:v for v in r["after_groups"] if v["script"]==audit.TOUR}
            self.assertEqual(g[5]["literal"],not r["stored"])
            self.assertTrue(g[6]["candidate"])

    def test_tour_returns_same_item_at_distinct_original_addresses(self):
        a,b=self.doc["tour"]
        self.assertEqual([a["ordinal"],b["ordinal"]],[5,6])
        self.assertNotEqual(a["position"],b["position"])
        self.assertEqual(a["requested"],b["requested"])
        self.assertEqual(a["post"][2],[2])
        self.assertEqual(b["post"][2],[])
        self.assertTrue(all(-1 not in r["post"][1]+r["post"][2] for r in (a,b)))

    def test_13_18_19_clean_inputs_do_not_reissue(self):
        for r in self.doc["states"]:
            if r["flag"] in (13,18,19):
                self.assertFalse(r["changes"])
                self.assertFalse(any(g["candidate"] for g in r["after_groups"] if g["number"]==r["flag"]))

    def test_independent_references_not_same_trial(self):
        self.assertFalse(self.doc["limits"]["same_input_is_same_trial"])
        self.assertTrue(any(r["independent_tour_replies"] for r in self.doc["states"]))
        for r in self.doc["states"]:
            for v in r["independent_windows"]:
                self.assertIn(v["comparison"],("actor5_and_controlled_field30","actor5_field30_not_read"))

    def test_missing_sp_is_not_default_zero(self):
        groups=self.doc["groups"]["2"]
        with self.assertRaises(ValueError):
            audit._evaluate(groups,[[],[],[2],1,20],None)

    def test_projection_never_creates_actual_clear(self):
        rows=self.doc["conditional_endpoints"]
        self.assertEqual(len(rows),37)
        self.assertEqual(sum(bool(r["clean_literal_matches"]) for r in rows),29)
        self.assertTrue(all(not r["actual_clear"] and not r["actual_reissue"] for r in rows))

    def test_event19_drift_item_not_clean_conjunct(self):
        r=audit._clearable(19,[[[5,2465]],[],[19],15,20],None)
        self.assertEqual(r,[{"script":"jaruga/event/20501ev1","ordinal":7,"group":1}])

    def test_no_player_write(self):
        self.assertTrue(all(not v for v in self.doc["limits"].values()))
