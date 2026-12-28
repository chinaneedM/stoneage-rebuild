"""Retain the input, callback and transfer positions of every MESSAGE opening."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_credit_effects as audit


class MessageCreditEffects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.source = audit.credits.load_report()
        cls.blocks = audit.credits._blocks()
        cls.grants = audit.grants.report()["grants"]
        cls.refs = audit._declarations(cls.blocks,cls.grants)

    def test_record_and_declaration_addresses(self):
        self.assertEqual(self.doc["summary"],dict(
            positions=100, groups=31, sections=28, inputs=94, shifted_contexts=22,
            quantities={"1":4,"2":1,"omitted":23}, duplicate_inputs=[[67,70,76],[68,71,77],[69,72,78]],
            redirected=[70,71,72,76,77,78], outcomes=dict(inserted=62,full_no_request=31,
            one_free_no_request=1,paged_no_request=6), requested=64,inserted=64,takes=16,
            reasserted=14,activated=[91,92]))
        self.assertEqual(self.doc["sha256"],audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"],"8df81a2e8f1c2dfc2a7922dbbcbc69ab8ba9b5a4beefc592ea1e4e100d781a85")
        self.assertFalse(any(self.doc["limits"].values()))
        for i,r in enumerate(self.rows):
            raw = self.source
            for k in r["position"]:
                raw = raw[k]
            self.assertEqual((r["index"],r["entry_index"],r["trace"]),(i,r["position"][1],audit.digest(raw)))
            self.assertEqual([r[k] for k in audit.OBSERVED],[raw[k] for k in audit.OBSERVED])
            self.assertEqual(r["input_trace"],audit.digest([r["script"],r["before"],r["roster"]]))
            self.assertEqual(r["input_indices"],[v["index"] for v in self.rows if r["input_trace"] == v["input_trace"]])
            ref = self.refs[r["script"],r["selected"][0]]
            self.assertEqual([r[k] for k in ("selected_section","selected_terms","transfer_position",
                             "transfer_context","transfer_line","transfer_line_sha256")],
                             [ref[k] for k in ("section","terms","position","context","line","line_sha256")])
            self.assertEqual(r["post"][0],r["before"][0]+r["added"])
            self.assertEqual(r["post"][2:],r["before"][2:])
            self.assertEqual(r["added"],[list(x) for x in zip(r["inserted"],r["requested"],strict=True)])

    def test_same_input_selects_earlier_owner(self):
        for offset in range(3):
            first = self.rows[67+offset]
            for i,item in ((70,18554),(76,18555)):
                row = self.rows[i+offset]
                self.assertEqual(row["input_trace"],first["input_trace"])
                self.assertNotEqual(row["position"],first["position"])
                self.assertNotEqual(row["section"],row["selected_section"])
                self.assertEqual(row["declared"],[item])
                self.assertEqual(row["selected_declared"],[18556])
                self.assertEqual(row["transfer_position"],first["transfer_position"])
                self.assertEqual(row["requested"],[18556] if offset != 2 else [])
        self.assertEqual(self.rows[73]["before"][0],[[5,18556]])
        self.assertEqual(self.rows[79]["before"][0],[[5,18556],[6,18554]])
        self.assertEqual(self.rows[79]["added"],[[7,18555]])
        self.assertEqual(self.rows[80]["position"],["entries",24,"preloaded","one_free"])

    def test_quantity_and_read_trace_are_independent_of_capacity(self):
        a,b,c,d = self.rows[63:67]
        self.assertEqual(a["selected_terms"],[[18544,2]])
        self.assertEqual(a["transfer_position"],[321,0])
        self.assertEqual(a["added"],[[5,18544],[6,18544]])
        self.assertEqual(d["added"],[[18,18544],[19,18544]])
        self.assertEqual(a["trace_sha256"],d["trace_sha256"])
        self.assertNotEqual(a["input_trace"],d["input_trace"])
        self.assertEqual([b["free"],c["free"]],[1,0])
        self.assertEqual([b["requested"],c["requested"]],[[],[]])
        for row in self.rows[18:24]:
            self.assertEqual((row["selected_terms"],row["header"],row["ops"]),([[2883,None]],[0,32,231],[]))

    def test_writes_on_existing_and_new_flags(self):
        for r in self.rows:
            self.assertEqual(r["activated"],sorted(set(r["post"][1])-set(r["before"][1])))
            self.assertEqual(r["reasserted"],[n for n in r["takes"] if n in r["before"][1]])
            if r["takes"]:
                self.assertTrue(r["added"])
                self.assertEqual(r["ops"][-1],["take",r["selected_number"]])
        self.assertEqual(self.rows[6]["reasserted"],[25])
        self.assertEqual(self.rows[91]["activated"],[47])
        self.assertEqual(self.rows[92]["activated"],[47])
        self.assertEqual(self.rows[93]["takes"],[])

    def test_reject_wrong_sources_or_preload_order(self):
        for i,patch in ((23,dict(selected=[2,1],status="selected")),(23,dict(requested=[18554])),
                        (24,dict(declared=[18556])),(22,dict(selected=[True,1]))):
            entries = list(self.source["entries"])
            entries[i] = dict(entries[i],**patch)
            with self.subTest(index=i,patch=patch),self.assertRaises(ValueError):
                audit._join(entries,self.blocks,self.grants)
        entries = deepcopy(self.source["entries"])
        entries[24]["preloaded"]["input"][0] = [[5,18554],[6,18556]]
        with self.assertRaises(ValueError):
            audit._join(entries,self.blocks,self.grants)
        records = [dict(row,type_line=row["line"]) if row["position"] == [321,0] else row for row in self.grants]
        with self.assertRaises(ValueError):
            audit._declarations(self.blocks,records)

    def test_reject_partial_pair_swapped_slots_and_changed_flags(self):
        for i,patch in ((63,dict(inserted=[6,5])),(63,dict(requested=[18544],inserted=[5])),
                        (6,dict(ops=[["create"],["insert"]])),(91,dict(post=[[[5,2753]],[],[44],1,20])),
                        (64,dict(requested=[18544],inserted=[19],header=[0,4,231]))):
            row = self.rows[i]
            owner = self.refs[row["script"],row["selected"][0]]
            with self.subTest(index=i), self.assertRaises(ValueError):
                audit._effects(row["before"],dict(row,**patch),owner)

    def test_lookup_isolated_by_observation_index(self):
        for value in (True,1.0,"63",-1,100):
            with self.assertRaises(ValueError):
                audit.report(index=value)
        audit.report(index=66)["added"].clear()
        self.assertEqual(audit.report(index=66)["added"],[[18,18544],[19,18544]])


if __name__ == "__main__":
    unittest.main()
