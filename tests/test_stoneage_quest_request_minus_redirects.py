"""The target group, selected group and supplementary scans stay separate."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_redirects as audit


class MinusRedirects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]:r for r in cls.doc["entries"]}
        cls.controls = {r["index"]:r for r in cls.doc["controls"]}
        cls.base = {r["index"]:r for r in audit.positions.report()["entries"]}

    def test_all_16_have_the_same_trace_as_their_selected_group_but_not_all_inputs_match(self):
        self.assertEqual(self.doc["summary"], dict(redirects=16, actual_positions=13,
            same_input=[63,106,117,128,224,284], differences={"now":1,"slots":9}, unit_controls=9,
            alternate_types={"ACCEPT":1,"MESSAGE":5}))
        for r in self.rows.values():
            self.assertEqual(r["trace"], r["actual"]["trace"])
            self.assertNotEqual(r["position"], r["actual"]["position"])
            self.assertEqual(r["actual"]["same_input"], r["before"] == r["actual"]["before"])
        self.assertEqual(self.rows[66]["before"][1], [29,30])
        self.assertEqual(self.rows[66]["actual"]["before"][1], [30])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_quantity_is_a_different_input_with_independent_read_addresses(self):
        doc, samples = audit.counts.collect()
        for r in self.rows.values():
            w = r["quantity"]
            if w:
                i = w["position"][1]
                self.assertEqual(w["trace"], audit.digest(doc["observations"][i]))
                self.assertEqual(w["layout"], "unit")
                self.assertEqual(w["count"], len(r["before"][0]))
                self.assertEqual(samples[i]["selected"], r["selected"])
                self.assertEqual(w["read_id"], [s for s,v in r["before"][0]])
                self.assertGreater(w["count"], len(r["actual"]["before"][0]))
                self.assertNotIn("post", w)
        self.assertEqual([self.rows[i]["quantity"]["count"] for i in (350,351,354)], [12,13,10])
        with self.assertRaises(ValueError):
            audit._quantity(dict(self.rows[350], header=None), doc, samples)

    def test_quantity_keys_from_collect_and_serialized_archive_agree(self):
        doc, samples = audit.counts.collect()
        for shape in (tuple, list):
            typed = dict(doc, targets=[shape(key) for key in doc["targets"]])
            for r in self.rows.values():
                self.assertEqual(audit._quantity(r, typed, samples), r["quantity"])
        wrong = dict(self.rows[350], ordinal=True)
        self.assertIsNone(audit._quantity(wrong, doc, samples))

    def test_no_keyword_and_no_header_are_not_the_same_thing(self):
        for i in (86,88,90,347):
            w = self.controls[i]
            self.assertEqual(w["differences"], ["keyword"])
            self.assertFalse(w["keyword"])
            self.assertTrue(w["standard"]["keyword"])
            self.assertEqual(w["selected_type"], "MESSAGE")
            self.assertIsNotNone(w["header"])
        self.assertEqual(self.controls[221]["differences"], ["end"])
        self.assertEqual(self.controls[221]["selected"], [2,1])
        self.assertIsNone(self.controls[221]["header"])

    def test_numbered_control_uses_the_other_receipts_own_address(self):
        r = self.controls[225]
        self.assertEqual((r["input_index"], r["standard"]["index"]), (220,224))
        self.assertEqual((r["selected_number"], r["selected"]), (46,[0,1]))
        w = r["numbered"]
        self.assertEqual(w["position"], ["openings",38])
        self.assertEqual(w["before"], [[[5,2769]],[46],[],65,20])
        doc = audit.numbered.openings.collect()
        self.assertEqual(w["trace"], audit.digest(doc["openings"][38]))
        self.assertNotIn("replies", w)
        damaged = deepcopy(doc)
        damaged["openings"][38] = doc["openings"][39]
        with self.assertRaises(ValueError):
            audit._alternate(r, self.base[224], list(audit.numbered._windows()), damaged)

    def test_cross_script_and_identical_keyword_free_output_rejected(self):
        with self.assertRaises(ValueError):
            audit._actual(self.rows[106], self.base[113])
        with self.assertRaises(ValueError):
            audit._alternate(self.controls[86], self.base[87], [], {})
        with self.assertRaises(ValueError):
            audit._actual(self.rows[66], dict(self.base[64], group=True))


if __name__ == "__main__":
    unittest.main()
