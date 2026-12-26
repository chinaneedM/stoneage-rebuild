from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_ticket_groups as tickets
from tools import stoneage_quest_request_event_review as review


class TicketGroups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc,cls.rows = tickets.collect()
        cls.previous = tickets.clocks.reconcile(review.report(),tickets.clocks.collect()[1])

    def test_only_unmodified_level_group_has_witnesses(self):
        self.assertEqual(self.doc["summary"],dict(sections=5,source_groups=20,witnessed_groups=5,
            unresolved_dr=15,controls=25,first_group_hits=15,other_section_hits=10))
        self.assertFalse(any(self.doc["limits"].values()))
        for row in self.rows:
            self.assertEqual((row["witnessed"],row["unresolved"]),([1],[2,3,4]))
            self.assertEqual([s["level"] for s in row["samples"]],[1,9,10,11,12])
            self.assertEqual([s["checked"] for s in row["samples"]],[1,1,1,4,4])
            self.assertEqual([s["selected"] for s in row["samples"]],[[0,1]]*3+[[2,1]]*2)
            self.assertEqual([s["prices"] for s in row["samples"]],[[],[],[],[33],[36]])

    def test_no_dr_field_or_repaired_value(self):
        for term in self.doc["observations"]:
            self.assertEqual(term[0][0][1],[8])
            self.assertTrue(all(t[1]==[] and t[3]==0 for t in term[0][1:]))

    def test_do_not_count_a_modified_control_as_a_hit(self):
        prior = tickets._sources()
        obs = deepcopy(self.doc["observations"])
        path = self.rows[0]["script"]
        obs[3] = prior[1][path]["match-2"]
        with self.assertRaises(ValueError):
            tickets._join(*prior,obs)
        with self.assertRaises(ValueError):
            tickets._join(*prior,obs[:-1])

    def test_distinct_structural_view_preserves_baseline(self):
        original = deepcopy(self.previous)
        updated = tickets.reconcile(self.previous,self.rows)
        self.assertEqual(self.previous,original)
        self.assertEqual(updated["summary"],dict(sections=1349,structured_sections=1344,
            source_groups=2762,selected_groups=2378,selected_sections=1309,
            fully_selected_sections=1263,remaining_sections=86,remaining_groups=384,malformed=5,
            reasons=dict(redirected=338,masked=23,service_stop=8,unresolved_dr=15)))
        for before,after in zip(original["entries"],updated["entries"],strict=True):
            if before["unresolved"] != "prior_dr":
                self.assertEqual(before,after)
            else:
                self.assertEqual([f["group"] for f in after["findings"]],[2,3,4])
                self.assertTrue(all(f["selected"] is None for f in after["findings"]))

    def test_reject_unknown_gaps_or_reused_openings(self):
        altered = deepcopy(self.previous)
        altered["entries"].reverse()
        with self.assertRaises(ValueError):
            tickets.reconcile(altered,self.rows)
        forged = deepcopy(self.rows)
        forged[0]["witnessed"].append(2)
        with self.assertRaises(ValueError):
            tickets.reconcile(self.previous,forged)

    def test_private_replay_requires_source(self):
        with TemporaryDirectory() as path:
            with self.assertRaises((ValueError,FileNotFoundError)):
                tickets.collect(Path(path))


if __name__ == "__main__":
    unittest.main()
