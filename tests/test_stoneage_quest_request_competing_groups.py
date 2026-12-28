"""Keep literal matches distinct from actual choices and recorded reads."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_competing_groups as audit


class CompetingGroups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.data = audit.controls.conditions.load_report()
        cls.refs = audit.controls.conditions.request_index()["requests"]
        cls.groups = audit.controls.conditions._resolve(cls.refs, cls.data["supplements"])
        cls.contrasts = audit.controls.report()["entries"]

    def test_every_condition_position(self):
        s = self.doc["summary"]
        self.assertEqual([s[k] for k in ("trials", "comparisons", "selected")], [296,709,118])
        self.assertEqual(s["literal_counts"], {"0":177, "1":97, "2":18, "3":2, "4":1, "5":1})
        self.assertEqual(len(s["cross_section"]), 12)
        self.assertEqual(len(s["same_section_only"]), 10)
        self.assertEqual(s["with_ended"], [253,254,268,270,272,279,281,283,284])
        self.assertEqual(s["ended_occurrences"], 15)
        self.assertEqual(s["first_literal_differs"], [253,254,279,284])
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        for i, r in enumerate(self.doc["entries"]):
            self.assertEqual([r["position"],r["index"]], [["observations",i],i])
            self.assertEqual(r["trace"], audit.digest(self.data["observations"][i]))
            self.assertEqual(sum(m["selected"] for m in r["matches"]), int(r["status"] == "REQUEST"))
            self.assertNotIn("reads", r)

    def test_cross_section_choices_at_the_same_level(self):
        a, b = audit.report(index=253), audit.report(index=255)
        self.assertEqual(a["before"], [[], [], [15], 16, 20])
        self.assertEqual(b["before"], [[], [], [], 16, 20])
        self.assertEqual([m["number"] for m in a["matches"]], [15,16])
        self.assertEqual([m["number"] for m in b["matches"]], [15])
        self.assertEqual([a["selected"], b["selected"]], [[3,1], [2,1]])
        self.assertEqual(a["header"], b["header"])
        r = audit.report(index=254)
        self.assertEqual(r["before"], [[], [], [15], 15, 20])
        self.assertEqual((r["selected"], r["stop"]), ([-1,-1], "_rand"))
        self.assertEqual([(m["number"], m["in_end"], m["selected"]) for m in r["matches"]], [(15, True, False)])

    def test_same_header_three_ended_numbers_two_unnumbered_groups(self):
        a, b = audit.report(index=279), audit.report(index=284)
        self.assertEqual([m["number"] for m in b["matches"]], [34,33,32,-1,-1])
        self.assertEqual([m["in_end"] for m in b["matches"]], [True,True,True,False,False])
        self.assertEqual([a["before"][3], b["before"][3]], [1,35])
        self.assertEqual([a["selected"], b["selected"]], [[4,2],[4,1]])
        self.assertEqual(a["header"], b["header"])
        self.assertEqual([a["distinct_sections"], b["distinct_sections"]], [4,4])
        self.assertEqual([m["number"] for m in audit.report(index=231)["matches"]], [10,10])

    def test_reject_misattributed_or_dropped_control(self):
        damaged = deepcopy(self.data)
        damaged["observations"][254] = self.data["observations"][252]
        # The two stops have identical numeric output. Check ownership by input too.
        self.assertEqual(damaged["observations"][254], self.data["observations"][254])
        wrong = deepcopy(self.contrasts)
        next(r for r in wrong if r["index"] == 254)["before"][2] = []
        with self.assertRaises(ValueError):
            audit._rows(self.refs, self.groups, damaged, wrong)
        with self.assertRaises(ValueError):
            audit._rows(self.refs, self.groups, self.data, self.contrasts[:-1])
        with self.assertRaises(ValueError):
            audit._scope([*self.refs, self.refs[0]], self.groups)

    def test_reject_changed_positive_group_or_absolute_index(self):
        damaged = deepcopy(self.data)
        damaged["observations"][284][0][1] = 2
        with self.assertRaises(ValueError):
            audit._rows(self.refs, self.groups, damaged, self.contrasts)
        for i in (True, -1, 296, 253.0, "254"):
            with self.assertRaises(ValueError):
                audit.report(index=i)
        audit.report(index=254)["matches"].clear()
        self.assertEqual(len(audit.report(index=254)["matches"]), 1)


if __name__ == "__main__":
    unittest.main()
