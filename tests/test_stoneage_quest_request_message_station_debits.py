"""Separate the four-slot MESSAGE input from its five-slot station control."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_station_debits as audit


class MessageStationDebits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.source = audit.messages.load_report()
        cls.station = audit.stations.load_report()
        cls.cases = list(audit._inputs(cls.source,audit.messages._catalogue()))
        cls.declaration = cls.doc["declaration"]

    def test_declaration_and_positions(self):
        self.assertEqual(self.doc["summary"],dict(groups=5,sections=1,terms=10,station_controls=5,
                         retained=20,station_retained=25,reasserted=5,station_reasserted=5,
                         matrix_comparisons=17,chain_comparisons=1))
        self.assertEqual(self.doc["sha256"],audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"],"3cd51a5e60c9418c6f36c2175f70bb8093fb28a94bee1f884b12a2b79498b07f")
        self.assertFalse(any(self.doc["limits"].values()))
        d = self.declaration
        self.assertEqual((d["catalogue_index"],d["position"],d["line"]),(206,["rows",138],50))
        self.assertEqual(d["terms"],[[v,1] for v in range(2507,2517)])
        for i,r in enumerate(self.rows):
            self.assertEqual((r["index"],r["position"],r["source"]),(i,["openings",i],audit.messages.NAME))
            self.assertEqual(r["trace"],audit.digest(self.source["openings"][i]))
            other = r["station_control"]
            self.assertEqual(other["position"],["observations","missing",i])
            self.assertEqual(other["trace"],audit.digest(self.station["observations"]["missing"][i]))
            self.assertEqual(other["source"],audit.stations.NAME)
            self.assertEqual(r["header"][1:],other["header"])
            for record in (r,other):
                self.assertEqual(record["section"],d["section"])
                self.assertEqual(record["selected_section"],d["section"])
                self.assertEqual(record["selected_number"],28)
                self.assertEqual(record["selected"],[3,i+1])

    def test_missing_material_and_flag_write(self):
        ids = list(audit.stations.REQUIRED)
        for i,r in enumerate(self.rows):
            alt = r["station_control"]
            self.assertEqual(r["missing"],ids[i])
            self.assertEqual(r["before"],[[[s,v] for s,v in enumerate(ids[:i]+ids[i+1:],5)],[28],[],31,20])
            self.assertEqual(r["extra_slot"],[9,ids[i]+1])
            self.assertEqual(alt["before"][0],[*r["before"][0],r["extra_slot"]])
            for record in (r,alt):
                self.assertEqual(record["before"],record["post"])
                self.assertEqual(record["ops"],[["take",28]])
                self.assertEqual(record["activated"],[])
                self.assertEqual(record["reasserted"],[28])
                self.assertIn(ids[i],record["absent_declarations"])
                self.assertEqual(record["retained"],record["before"][0])
            self.assertIn(ids[i]+1,r["absent_declarations"])
            self.assertNotIn(ids[i]+1,alt["absent_declarations"])
            self.assertEqual([r[k] for k in ("cleared","requested","inserted")],[[],[],[]])
            self.assertEqual([alt[k] for k in ("stop","cleared","requested","inserted")],[None]*4)

    def test_chain_and_matrix_are_different_controls(self):
        self.assertEqual([r["index"] for r in self.rows if r["chain_comparisons"]],[4])
        ref, = self.rows[4]["chain_comparisons"]
        self.assertEqual((ref["position"],ref["site"],ref["next_site"]),(["observations","chain",4],15,19))
        self.assertEqual(self.station["observations"]["chain"][4]["post"],self.rows[4]["before"])
        self.assertEqual([len(r["matrix_comparisons"]) for r in self.rows],[4,2,4,4,3])
        for r in self.rows:
            for ref in r["matrix_comparisons"]:
                self.assertNotEqual(ref["position"][-1],62)
                raw = self.station["observations"]["matrix"][ref["position"][-1]]
                self.assertEqual(ref["trace"],audit.digest(raw))
                self.assertEqual(raw[:5],[ref["site"],2,[],r["missing"]+1,5])
                self.assertNotEqual(ref["slot"],r["extra_slot"][0])

    def test_reject_reordered_groups_or_invented_callbacks(self):
        for patch in (dict(selected=[3,True]),dict(cleared=[]),dict(stop="return"),dict(missing=2509)):
            station = deepcopy(self.station)
            station["observations"]["missing"][0].update(patch)
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                audit._join(self.cases,station,self.declaration)
        with self.assertRaises(ValueError):
            audit._join(self.cases[::-1],self.station,self.declaration)
        for field,value in (("ops",[]),("cleared",[5]),("post",self.rows[0]["station_control"]["post"])):
            raw = dict(self.source["openings"][0],**{field:value})
            with self.subTest(field=field),self.assertRaises(ValueError):
                audit._observe(0,1,self.rows[0]["before"],raw,self.declaration)

    def test_reject_substituted_terms_or_matrix_value(self):
        changed = deepcopy(self.source)
        changed["conditions"][audit.KEY][0][1][2] += 1
        debit = audit._load(audit.operands.NAME,audit.operands.BLOB)
        with self.assertRaises(ValueError):
            audit._declaration(audit.messages._catalogue()[audit.KEY],changed,self.station,debit)
        altered = deepcopy(self.station)
        altered["observations"]["matrix"][62][3:5] = [2516,5]
        with self.assertRaises(ValueError):
            audit._join(self.cases,altered,self.declaration)

    def test_query_uses_original_debit_index(self):
        for value in (True,2.0,"3",5,-1):
            with self.assertRaises(ValueError):
                audit.report(index=value)
        audit.report(index=3)["post"][0].clear()
        self.assertEqual(len(audit.report(index=3)["post"][0]),4)


if __name__ == "__main__":
    unittest.main()
