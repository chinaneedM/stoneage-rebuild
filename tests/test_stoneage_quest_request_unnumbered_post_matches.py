from copy import deepcopy
from pathlib import Path
import unittest

from tools import stoneage_quest_request_unnumbered_post_matches as audit


class PostMatches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = {r["opening"]["position"][1]:r for r in audit.issues.report()["entries"]}
        cls.scans = audit.minus.report()["entries"]

    def test_source_sets_do_not_inflate_results(self):
        doc = audit.report()
        self.assertEqual(doc["sha256"], "b0cad44cb864e22c7df9eb9bb99a0f1b5bda99e6b47808d2390c0188171d63df")
        self.assertEqual(doc["sha256"], audit.digest(doc["entries"]))
        self.assertEqual(doc["summary"], dict(groups=30, matched=16, addresses=20, two_sources=[13,78,84,136],
                        original_state=[136,177,266,279], results=dict(early_remove=2, confirmed_remove=2,
                        reasserted=3, message=5, same_request=4, unmatched=14)))
        self.assertFalse(any(doc["limits"].values()))

    def test_cleared_before_and_after_reply(self):
        for i, item, target in [(136,2593,8),(279,2603,93),(177,2552,11),(266,2575,47)]:
            r = audit.report(index=i)
            comp = r["comparison"]
            self.assertEqual(r["added"], [[5,item]])
            self.assertEqual(comp["input"], r["post"])
            if i in (136,279):
                self.assertEqual(comp["addresses"][-1]["position"], ["openings",target])
                self.assertEqual(comp["change"], [[["remove"]],[5],[],[],r["before"]])
                self.assertNotIn("confirmation",comp)
            else:
                self.assertEqual(comp["confirmation"]["position"], ["trials",target])
                self.assertEqual(comp["final"]["reply"],1)
                self.assertEqual(comp["post"],r["before"])

    def test_unchanged_request_is_not_a_new_issue(self):
        for i in (58,61,91,94):
            r = audit.report(index=i)
            self.assertFalse(r["requested"])
            self.assertEqual(r["post"], r["before"])
            self.assertEqual(r["comparison"]["section"], r["section"])
            self.assertEqual(r["comparison"]["role"], "REQUEST")
        for i in (174,263):
            self.assertIsNone(audit.report(index=i)["comparison"])

    def test_no_moved_or_synthetic_opening(self):
        for field, value in (("section","bad"),("keyword",True),("index",389),("selected",[4,True])):
            r = audit.deliveries.report(index=177)
            w, = [w for w in r["comparisons"] if not w["differences"]]
            w[field] = value
            with self.assertRaises(ValueError):
                audit._accept(self.source[177],w,self.scans)

    def test_wrong_phase_or_different_return(self):
        w, = [w for w in audit.deliveries.report(index=266)["comparisons"] if not w["differences"]]
        for key in ("post","phase","trial"):
            scans = list(self.scans)
            scans[389] = deepcopy(scans[389])
            trial = scans[389]["trial"]
            if key == "post":
                trial["post"][2] = [17]
            elif key == "phase":
                trial["stages"]["decision"]["ops"] = [["remove"]]
            else:
                trial["position"][1] = 11
            with self.assertRaises(ValueError):
                audit._accept(self.source[266],w,scans)

    def test_two_sources_must_agree(self):
        first = audit.rechecks.report(index=136)
        for field, value in (("early_change",None),("header",[0,1,231]),("selected",[23,2])):
            second = audit.messages.report(index=136)
            second["witnesses"][0][field] = value
            with self.assertRaises(ValueError):
                audit._message(self.source[136],first,second)

    def test_queries_are_absolute_and_independent(self):
        for idx in (True, 136.0, 138, -1, "279"):
            with self.assertRaises(ValueError):
                audit.report(index=idx)
        audit.report(index=117)["comparison"]["addresses"].clear()
        self.assertEqual(audit.report(index=117)["comparison"]["addresses"][0]["position"],["observations",121])

    def test_table(self):
        path = Path(__file__).resolve().parents[1]/"docs/continuity/STONEAGE-QUEST-UNNUMBERED-POSTS-20261228.md"
        self.assertIn("\n".join(audit.table(audit.report()["entries"])), path.read_text(encoding="utf-8"))
