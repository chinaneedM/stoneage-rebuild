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

    def assert_bad_change(self, case, index, **fields):
        # Exercise the observation checker before the frozen blob comparison.
        rows = deepcopy(self.rows)
        rows[case][index].update(fields)
        with self.assertRaises(ValueError):
            d._package(rows, self.doc["sources"])

    def test_each_contact_requires_the_recorded_group_and_replies(self):
        for name, rows in self.rows.items():
            for i, row in enumerate(rows):
                for key in ("selected", "headers", "replies", "stop", "decline", "requested"):
                    with self.subTest(case=name, index=i, field=key):
                        self.assert_bad_change(name, i, **{key: None})
        for change in (dict(replies=[8, 1]), dict(headers=[[12, 234], [1, 430]]),
                       dict(selected=[[True, 2]]*3), dict(selected=[[1, 2], [1, 2], [1, 1]])):
            self.assert_bad_change("from39", 1, **change)
        self.assert_bad_change("via_aux", 1, selected=[[1, 1]]*3)
        self.assert_bad_change("items1-2767", 0, replies=[4, True])
        self.assert_bad_change("initial", 6, replies=[4, True])
        self.assert_bad_change("initial", 6, post=self.rows["initial"][5]["post"])
        self.assert_bad_change("end_insert", 0, requested=[2769])
        self.assert_bad_change("swap_factory", 0, requested=[2770])

    def test_unselected_stops_are_distinct_from_a_silent_return(self):
        for case in ("low27", "missing20"):
            self.assert_bad_change(case, 0, stop="return")
            self.assert_bad_change(case, 0, selected=[[3, 1]])
        self.assert_bad_change("without_22", 0, stop="_rand")
        self.assert_bad_change("from39", 2, stop="_rand")
        self.assert_bad_change("finish27", 0, replies=[4, 1, 32])

    def test_no_trailing_or_duplicate_slots(self):
        for case, index in (("initial", 2), ("initial", 5), ("later", 1)):
            with self.subTest(case=case, index=index):
                self.assert_bad_change(case, index, inserted=self.rows[case][index]["inserted"] + [19])
        self.assert_bad_change("initial", 2, inserted=[5, 5])
        self.assert_bad_change("items2-2767", 0, cleared=[5, 5])
        self.assert_bad_change("swap_factory", 0, requested=[2769, 2769])
        for slots in ([[5, 2533], [5, 2533]], [[5.0, 2533]]):
            with self.assertRaises(ValueError):
                d._delta([slots, [27], [], 30, 20], self.rows["finish_active"][0])

    def test_only_integer_slots_and_operands(self):
        for key, value in (("cleared", [5.0]), ("inserted", [5.0]), ("inserted", [True]),
                           ("inserted", [20]), ("requested", [True]), ("requested", [2770.0])):
            with self.subTest(key=key, value=value):
                self.assert_bad_change("from39", 2, **{key: value})
        self.assert_bad_change("swap_factory", 0, requested=[False])
        self.assert_bad_change("initial", 1, changes=[[True, [["remove"], ["take", 20]]]])

    def test_callback_order_and_correspondence(self):
        for ops in ([["insert"], ["create"]], [["create"]], [["remove"], ["create"], ["insert"]],
                    [["create", 2487], ["insert"]]):
            with self.subTest(ops=ops):
                self.assert_bad_change("initial", 2, changes=[[2, ops]])
        self.assert_bad_change("initial", 5, changes=[[2, [["insert"]]]])
        self.assert_bad_change("initial", 2, changes=[[1, [["create"], ["insert"]]]])
        self.assert_bad_change("finish27", 0, changes=[
            [3, [["remove"], ["create"], ["insert"], ["clear", 21], ["finish", 27]]]])
        self.assert_bad_change("finish_active", 0, changes=[
            [3, [["remove"], ["create"], ["insert"], ["finish", 27], ["clear", 27]]]])

    def test_failed_creation_and_failed_insertion_are_distinct(self):
        for prefix in ("end_", "swap_"):
            factory, insert = (self.rows[prefix + fault][0] for fault in ("factory", "insert"))
            self.assertEqual(factory["post"], insert["post"])
            self.assertEqual(factory["inserted"], [])
            self.assertEqual(insert["inserted"], [])
            self.assert_bad_change(prefix + "insert", 0, changes=factory["changes"])
            self.assert_bad_change(prefix + "factory", 0, changes=insert["changes"])

    def test_unrecorded_debit_or_selection(self):
        for k, key, value in (("items2-2767","cleared",[5]), ("low46","selected",[[0,1]]),
                              ("finish_active","post",[[],[],[27],30,20])):
            bad = deepcopy(self.doc)
            bad["observations"][k][0][key] = value
            with self.assertRaises(ValueError):
                d.verify(bad)


if __name__ == "__main__":
    unittest.main()
