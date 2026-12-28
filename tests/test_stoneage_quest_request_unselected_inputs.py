"""Keep the 62 outstanding inputs distinct from 68 outstanding positions."""
from copy import deepcopy
from pathlib import Path
import unittest

from tools import stoneage_quest_request_unselected_inputs as audit


class UnselectedInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.trials = audit.competing.report()["entries"]
        cls.refs = audit.controls.report()["entries"]

    def test_partition_and_source_addresses(self):
        counts = self.doc["summary"]
        self.assertEqual(counts["literal_match"], [254])
        self.assertEqual(counts["distinct_controls"], 46)
        self.assertEqual(len(counts["repeated"]), 11)
        self.assertEqual(counts["pending"], dict(inputs=62, scripts=29, trials=68,
                                                 fields=dict(end=31,level=18,now=12,slots=7)))
        self.assertEqual(counts["independent"], dict(inputs=41, scripts=36, trials=47,
                                                     fields=dict(level=23,end=10,slots=7,field30=4,now=3)))
        self.assertEqual(len(self.doc["entries"]), 103)
        self.assertEqual(sorted(i for r in self.doc["entries"] for i in r["indices"]),
                         sorted(r["index"] for r in self.refs))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_empty_return_and_low_level_stop_have_real_controls(self):
        a, b = audit.report(index=180), audit.report(index=254)
        self.assertEqual([a["stop"], b["stop"]], ["return","_rand"])
        self.assertEqual(a["matches"][0]["position"], ["observations","controls","level_0"])
        self.assertEqual(b["matches"][0]["position"], ["observations","16","low"])
        term, = b["occurrences"][0]["true_groups"]
        self.assertEqual([term["number"],term["in_end"],term["selected"]], [15,True,False])
        self.assertFalse(a["occurrences"][0]["true_groups"])

    def test_reopened_snapshot_is_not_a_new_per_trial_control(self):
        a = audit.report(index=129)
        self.assertEqual(a["indices"], [127,129,131])
        self.assertEqual(a, audit.report(index=131))
        self.assertEqual([w["position"] for w in a["matches"]], [["trials",0,k,3] for k in (0,3)])
        self.assertEqual(len(a["occurrences"]), 3)
        self.assertFalse(audit.report(index=137)["matches"])
        self.assertEqual(audit.report(index=137)["same_receipt"][0]["position"], ["repeat_openings",0])
        a["occurrences"].clear()
        self.assertEqual(len(audit.report(index=127)["occurrences"]), 3)

    def test_alternate_inputs_are_not_independent_matches(self):
        for i in (214,221):
            r = audit.report(index=i)
            self.assertTrue(r["different_field30"])
            self.assertFalse(r["matches"])
        r = audit.report(index=199)
        self.assertTrue(r["different_roster"])
        damaged = deepcopy(self.refs)
        v = next(s for s in damaged if s["index"] == 199)
        v["matches"].append(v["different_roster"][0])
        with self.assertRaises(ValueError):
            list(audit._inputs(self.trials, damaged))

    def test_reject_unstable_equal_inputs_and_incomplete_scope(self):
        damaged = deepcopy(self.refs)
        next(r for r in damaged if r["index"] == 45)["matches"].clear()
        for d in (damaged, self.refs[:-1], self.refs + self.refs[:1]):
            with self.assertRaises(ValueError):
                list(audit._inputs(self.trials, d))
        for i in (180.0, "254", True, 253, 121, 296):
            with self.assertRaises(ValueError):
                audit.report(index=i)

    def test_readable_pending_table(self):
        page = Path(audit.__file__).resolve().parents[1] / "docs/continuity/STONEAGE-QUEST-UNSELECTED-INPUTS-20261228.md"
        lines = list(audit.table(self.doc["entries"]))
        self.assertEqual(len(lines), 31)
        self.assertIn("\n".join(lines), page.read_text(encoding="utf8"))


if __name__ == "__main__":
    unittest.main()
