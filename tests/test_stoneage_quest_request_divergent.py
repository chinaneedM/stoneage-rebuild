from copy import deepcopy
import unittest
from tools import stoneage_quest_request_divergent as d


class DivergentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = d.load_report()
        cls.rows = cls.doc["observations"]

    def test_numbered_scope(self):
        self.assertEqual(len(self.doc["sources"]["owners"]), 12)
        self.assertEqual(len(self.doc["sources"]["sections"]), 18)
        self.assertEqual(len(self.rows), 28)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_random_stop_cannot_supply_end22(self):
        pre = self.rows["initial"]
        self.assertEqual(pre[-2]["post"], [[],[21],[20],1,20])
        self.assertNotIn("post", pre[-1])
        self.assertEqual(self.rows["later"][-1]["post"], [[[5,2489]],[],[20,21,22],1,20])
        self.assertEqual(self.rows["without_22"][0]["post"], pre[-2]["post"])

    def test_partial_debit(self):
        a,b = (self.rows[k][-1] for k in ("exchange27","exchange_both"))
        self.assertEqual(a["post"], b["post"])
        self.assertEqual((a["cleared"], b["cleared"]), ([], [6]))
        self.assertEqual(self.rows["finish_active"][-1]["post"], self.rows["finish27"][-1]["post"])
        self.assertEqual(self.rows["zero27"], self.rows["request27"])

    def test_alternative_sources_and_missing_material(self):
        for i,n in enumerate((39,40,42)):
            first,second,last = self.rows[f"from{n}"]
            self.assertEqual(first["selected"][0], [i,1])
            self.assertEqual(second["selected"][0], [1,2])
            self.assertEqual(second["cleared"], [])
            self.assertEqual(last["post"], [[[5,2770]],[],[4,n,46],65,21])
        self.assertEqual(self.rows["items2-2767"][0]["cleared"], [5,6])
        self.assertEqual(self.rows["items1-2769"][0]["changes"], [])

    def test_no_missing_reward_promoted(self):
        for fault in ("factory","insert"):
            self.assertEqual(self.rows["end_"+fault][0]["post"], [[],[],[4,39,46],65,21])
            self.assertEqual(self.rows["swap_"+fault][0]["post"], [[],[46],[4,39],65,20])

    def test_unrecorded_debit_or_selection(self):
        for k, key, value in (("items2-2767","cleared",[5]), ("low46","selected",[[0,1]]),
                              ("finish_active","post",[[],[],[27],30,20])):
            bad = deepcopy(self.doc)
            bad["observations"][k][0][key] = value
            with self.assertRaises(ValueError):
                d.verify(bad)


if __name__ == "__main__":
    unittest.main()
