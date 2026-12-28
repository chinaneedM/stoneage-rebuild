"""The final selected section owns the observed effects."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_reselections as audit


class Reselections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = audit.positions.report()["entries"]
        cls.arc = dict(remaining=audit.remaining.report()["entries"], handoff=audit.handoff.report()["entries"])
        cls.blocks = audit.frozen_catalogue()["source_event_blocks"]
        cls.doc = audit.report()

    def test_counts_and_addresses(self):
        self.assertEqual(self.doc["summary"], dict(
            trials=43, groups=17, outcomes=dict(handoff={"MESSAGE":23, "none":6},
                                                remaining={"ACCEPT":5, "MESSAGE":7, "none":2}),
            comparisons=[[179,178],[304,307],[322,323],[338,337],[343,341]], removed=2, added=8))
        self.assertEqual(len({(w["source"],tuple(w["position"])) for w in self.doc["entries"]}), 43)
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_five_confirmations_share_slots_with_another_group(self):
        base = {r["index"]:r for r in self.base}
        for r in self.doc["entries"]:
            t = r["comparable_opening"]
            if t is None:
                self.assertFalse(r["removed"] or r["added"])
                continue
            other = base[t["index"]]
            self.assertNotEqual(other["index"], r["index"])
            self.assertEqual(other["before"][0], r["supplied"])
            self.assertEqual(other["selected"], [r["final"]["ordinal"],r["final"]["group"]])
            self.assertEqual(other["section"], r["final"]["section"])
            self.assertEqual(t["unknown"], ["now","end","field17"])
            self.assertNotIn("replies", t)

    def test_changed_group_without_changed_ordinal(self):
        r, = [x for x in self.doc["entries"] if x["index"] == 304]
        self.assertEqual(r["initial"], [0,2])
        self.assertEqual(r["final"]["ordinal"], 0)
        self.assertEqual(r["final"]["group"], 5)
        self.assertEqual((r["removed"], r["added"]), ([[5,2252]], [[5,2414]]))

    def test_unrecorded_group_never_filled_from_catalogue(self):
        for r in self.doc["entries"]:
            if r["archive"] == "handoff" and r["final"]:
                self.assertIsNone(r["final"]["group"])
            if r["final_type"] == "none":
                self.assertIsNone(r["final"])

    def test_reject_wrong_target_or_changed_source(self):
        for kind in self.arc:
            copy = deepcopy(self.arc)
            copy[kind][0]["section"] = ""
            with self.assertRaises(ValueError):
                audit._rows(self.base, copy, self.blocks)
        copy = deepcopy(self.base)
        next(r for r in copy if r["index"] == 178)["before"][0].append([5,2480])
        with self.assertRaises(ValueError):
            audit._rows(copy, self.arc, self.blocks)


if __name__ == "__main__":
    unittest.main()
