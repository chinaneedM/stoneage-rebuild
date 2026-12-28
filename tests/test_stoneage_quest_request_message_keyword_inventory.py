import unittest

from tools import stoneage_quest_request_message_keyword_inventory as audit


class KeywordInventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.receipt,cls.rows = audit.keywords.collect()

    def test_scope_and_positions(self):
        d = self.doc
        self.assertEqual(d["sha256"],"71bc93a0b60bddadb5d65cd32a1cc5ad8efee06e8c0f7352842d91141ace9225")
        self.assertEqual(d["sha256"],audit.digest(d["entries"]))
        self.assertEqual(d["summary"]["shifted"],list(range(25,48,2)))
        self.assertEqual([d["summary"][k] for k in ("positions","targets","removed","inserted","reused")],
                         [317,192,240,192,192])
        self.assertFalse(any(d["limits"].values()))

    def test_sources_and_implicit_quantities(self):
        data = audit._load(audit.grants.NAME,audit.grants.BLOB)
        locators = set()
        for r in self.doc["entries"]:
            first, second = r["declaration"]["transfers"]
            self.assertEqual(first["line"]+1,second["line"])
            for w,item in zip((first,second), (r["debit_id"],r["credit_id"]),strict=True):
                raw = data
                for k in w["position"]:
                    raw = raw[k]
                self.assertEqual(audit.digest(raw),w["trace"])
                self.assertEqual(w["terms"], [[item,None]])
                locators.add(tuple(w["position"]))
        self.assertEqual(len(locators),96)

    def test_two_scripts_per_pair(self):
        for r in self.doc["entries"]:
            peer = self.doc["entries"][r["other_script_index"]]
            self.assertEqual(peer["other_script_index"],r["index"])
            self.assertNotEqual(r["script"],peer["script"])
            self.assertNotEqual(r["section"],peer["section"])

    def test_inventory_order_and_duplicates(self):
        for r in self.doc["entries"]:
            e = r["effects"]
            self.assertEqual(e["extra"]["removed"],[[5,r["debit_id"]],[6,r["debit_id"]]])
            self.assertEqual(e["extra"]["added"],[[5,r["credit_id"]]])
            self.assertEqual(e["held"]["retained"],[[6,r["credit_id"]]])
            self.assertEqual(e["extra"]["post_trace"],e["primary"]["post_trace"])
            self.assertNotEqual(e["extra"]["input_trace"],e["primary"]["input_trace"])
            self.assertEqual(e["full"]["reused"],[5])
            self.assertEqual(e["full"]["retained"],[[i,2479] for i in range(6,20)])

    def test_reject_reordered_calls_and_wrong_post_even_with_new_raw(self):
        r = self.rows[0]
        for tag,field,value in (("extra","cleared",[6,5]), ("extra","inserted",[6]), ("primary","grant",True),
                                ("full","post",r["post"]), ("empty","ops",[["remove"]])):
            obs = dict(r if tag == "primary" else r["controls"][tag], **{field:value})
            raw = [obs[k] for k in audit.keywords.COLUMNS]
            with self.assertRaises(ValueError):
                audit._effect(r,0,tag,obs,raw)

    def test_reject_shifted_or_quantified_declaration(self):
        r = self.rows[25]
        doc = audit._load(audit.operands.NAME,audit.operands.BLOB)
        data = audit._load(audit.grants.NAME,audit.grants.BLOB)
        blocks = audit.frozen_catalogue()["source_event_blocks"]
        g, = [a for a in audit.grants.report()["grants"] if a["script"] == r["script"] and a["ordinal"] == r["ordinal"]]
        for change in (dict(terms=[[r["credit_id"],1]]),dict(context=r["ordinal"]),dict(line=g["line"]-1)):
            with self.assertRaises(ValueError):
                audit._declarations([r],blocks,doc,[dict(g,**change)],data)

    def test_bad_index(self):
        for i in (-1,False,True,0.0,48,"2"):
            with self.assertRaises(ValueError):
                audit.report(index=i)
        a = audit.report(index=1)
        a["effects"].clear()
        self.assertIn("primary",audit.report(index=1)["effects"])
