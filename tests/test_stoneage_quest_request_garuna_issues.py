"""Protect group ordering, level, source role and non-issue trials."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_garuna_issues as audit


class GarunaIssues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]

    def test_complete_scope(self):
        self.assertEqual(self.doc["summary"], dict(groups=4, replies=14, indexed=4, same_header=12, same_input=0,
                         outcomes=dict(taken=6, full=2, abandon=2, factory=2, insert=2), reasserted=8))
        self.assertEqual([r["position"][-1] for r in self.rows], [40, 43, 71, 74])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_held_item_and_empty_bag(self):
        for r in self.rows:
            route, = [s for s in r["replies"] if s["indexed"]]
            self.assertEqual(route["differences"], ["slots", "level"])
            self.assertEqual(route["before"][0], [[5, 2414]])
            for s in r["replies"]:
                if s["control"] == "no_2414":
                    self.assertEqual(s["differences"], ["level"])
                    self.assertEqual(s["inserted"], [5])
                    self.assertEqual((s["before"][3], r["before"][3]), (31, 1))
                elif s["outcome"] in ("factory", "insert", "full"):
                    self.assertEqual(s["before"], s["post"])
                    self.assertEqual(s["inserted"], [])
                elif s["control"] == "abandon":
                    self.assertFalse(s["same_header"])

    def test_other_phases_are_not_takes(self):
        records = self.doc["reassertions"]
        self.assertEqual({r["selected"][0] for r in records}, {2, 4, 7})
        for r in records:
            self.assertIn(r["number"], r["before"][1])
            self.assertEqual(r["before"][1:], r["post"][1:])
        for raw in (dict(replies=[4]), dict(selected=[8, 1]), dict(before=[[], [], [], 1, 20])):
            row = dict(records[0], changes=[[0, [["take", records[0]["number"]]]]], replies=None)
            row.update(raw)
            with self.assertRaises(ValueError):
                list(audit._reassertions([dict(contacts=[row])]))

    def test_reject_wrong_group_predecessor_and_owner(self):
        data = audit.garuna.load_report()
        row = self.rows[0]
        trial, = [s for s in row["replies"] if s["control"] == "route"]
        raw = audit._at(data, trial["position"])
        sample = dict(trial, script=row["script"], selected=[8, 1])
        audit._compare(row, sample, raw)
        for patch in (dict(selected=[8, True]), dict(script=self.rows[2]["script"]),
                      dict(before=row["before"]), dict(position=["observations", "routes", "24-25", 2])):
            with self.assertRaises(ValueError):
                audit._compare(row, dict(sample, **patch), raw)
        broken = deepcopy(raw)
        broken["changes"] = []
        with self.assertRaises(ValueError):
            audit._compare(row, sample, broken)
