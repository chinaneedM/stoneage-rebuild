"""The same selected group does not make an individual receipt a joint one."""
from copy import deepcopy
from pathlib import Path
import unittest

from tools import stoneage_quest_request_joint_comparisons as audit


class JointComparisons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]:r for r in cls.doc["entries"]}
        cls.raw = audit.groups.report()["entries"]
        cls.cost = audit.costs.report()

    def test_table_and_scope(self):
        s = self.doc["summary"]
        self.assertEqual(s["paid_groups"], [64,97,105,110])
        self.assertEqual(s["joint"]["singles"], 22)
        self.assertEqual(s["joint"]["matrix_exact_joint"], 2)
        self.assertEqual(s["outcomes"], dict(abandon=2, factory=2, full=2, insert=2, taken=2))
        self.assertEqual([s["extra"],s["later_controls"],s["joint_replies"]], [10,1,0])
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        doc = Path(audit.__file__).resolve().parents[1] / "docs/continuity/STONEAGE-QUEST-JOINT-INPUTS-20261228.md"
        self.assertIn("\n".join(audit.table(self.doc["entries"])), doc.read_text(encoding="utf8"))

    def test_same_trace_in_different_scripts_does_not_join(self):
        for a,b in [(46,77),(64,97),(105,110),(216,223)]:
            self.assertEqual(self.rows[a]["trace"], self.rows[b]["trace"])
            self.assertNotEqual(self.rows[a]["script"], self.rows[b]["script"])
            with self.assertRaises(ValueError):
                audit._bind(self.rows[a], self.raw[b])

    def test_later_branch_has_extra_slots_and_different_level(self):
        r = self.rows[284]
        self.assertEqual(len(r["competing"]), 5)
        self.assertEqual((r["later"]["replies"], r["later"]["single_index"]), ([32,8],279))
        self.assertEqual(r["later"]["differences"], ["slots","level"])
        self.assertEqual([r["selected"], r["later"]["selected"]], [[4,1],[4,2]])
        raw = deepcopy(audit.relay.load_report()["observation"]["controls"]["later-branch"])
        raw["selected"][0][1] = 1
        with self.assertRaises(ValueError):
            audit._relay(r, raw)

    def test_selected_singles_do_not_cover_both_groups(self):
        for i, single, charged, added in [(64,58,5,3),(97,94,5,3),(105,103,6,4),(110,106,6,4)]:
            fee = self.rows[i]["cost"]
            self.assertEqual(fee["single_indices"], [single])
            self.assertEqual([len(fee[k]) for k in ("charged","inserted","charged_without_insertion")],
                             [charged,added,2])
            self.assertFalse(set(fee["inserted"]) & set(fee["charged_without_insertion"]))
            for group in self.rows[i]["singles"]:
                self.assertFalse(group["receipt"]["inserted"])
                self.assertFalse(group["receipt"]["requested"])

    def test_reject_substituted_fee_trial_and_changed_single_reply(self):
        owner, trials = self.cost["sites"][0], self.cost["entries"][:10]
        for row in (dict(trials[0], single_index=61), dict(trials[0], differences=[]), self.cost["entries"][10]):
            with self.assertRaises(ValueError):
                audit._cost(self.rows[64], owner, [row,*trials[1:]])
        damaged = deepcopy(owner)
        damaged["singles"][0]["receipt"]["wallet_recorded"] = True
        with self.assertRaises(ValueError):
            audit._cost(self.rows[64], damaged, trials)

    def test_additional_issues_stay_on_their_own_input(self):
        for i, pos in [(46,40),(77,74)]:
            r = audit.report(index=i)
            self.assertEqual([v["single_index"] for v in r["additional"]], [pos]*5)
            self.assertTrue(all(v["differences"] for v in r["additional"]))
        for invalid in (213,97.0,False,"216"):
            with self.assertRaises(ValueError):
                audit.report(index=invalid)


if __name__ == "__main__":
    unittest.main()
