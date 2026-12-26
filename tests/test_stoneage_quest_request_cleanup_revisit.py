from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_cleanup_revisit as review


class RevisitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc, cls.rows = review.collect()
        cls.source, cls.entries = review.flags.collect()
        cls.trials = cls.doc["trials"]

    def test_complete_replay_matrix_and_closed_boundaries(self):
        self.assertEqual(self.doc["summary"], dict(sections=5,groups=7,inputs=14,sequences=56,
            callbacks=224,helper_resumptions=56,notices=56,repeated_offers=28,random_fallback_stops=28,
            conflicting_controls=28,physical_item_changes=0,native_actor_returns=0,writable_sections=0))
        self.assertEqual(self.doc["modes"],["accept","refuse","ack_without_write","write_without_ack"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_same_header_opposite_revisit(self):
        for r in self.rows:
            outcomes = r["outcomes"]
            self.assertEqual({tuple(o["notice"]) for o in outcomes.values()},{(0,1,231)})
            for name in ("accept","write_without_ack"):
                o = outcomes[name]
                self.assertIsNone(o["reopened"])
                self.assertEqual(o["stop"],"_rand")
                self.assertNotIn(r["flag"],o["after"][2])
            for name in ("refuse","ack_without_write"):
                o = outcomes[name]
                self.assertEqual(o["reopened"],[0,12,237])
                self.assertEqual(o["stop"],"return")
                self.assertEqual(o["before"],o["after"])
                self.assertIn(r["flag"],o["after"][2])

    def test_no_item_or_guard_drift(self):
        for r in self.rows:
            for o in r["outcomes"].values():
                self.assertEqual(o["before"][:2],[[[5,2479]],[6]] if r["guarded"] else [[],[]])
                self.assertEqual(o["before"][:2],o["after"][:2])
                self.assertEqual(o["before"][3:],o["after"][3:])
                self.assertEqual(17 in o["after"][2],r["guarded"])

    def test_only_confirm_enters_helper(self):
        for group in self.trials:
            for sequence in group:
                self.assertEqual([s[0] for s in sequence],[None,4,1,None])
                self.assertEqual([len(s[5]) for s in sequence],[0,4,0,0])
                self.assertEqual(sequence[1][5][-1][:2],["write","end"])
                self.assertEqual(sequence[2][1:6],[[],[],None,"return",[]])
                self.assertEqual(sequence[1][-1],sequence[2][-1])
                self.assertEqual(sequence[2][-1],sequence[3][-1])

    def test_reject_crossed_state_or_ack_with_same_header(self):
        for step, field in ((1,5),(1,6),(3,1),(3,3),(3,4),(3,6)):
            changed = deepcopy(self.trials)
            changed[0][0][step][field] = self.trials[0][1][step][field]
            with self.assertRaises(ValueError):
                review._join(self.source,self.entries,changed)

    def test_reject_forged_source_reordered_controls_and_dropped_close(self):
        entries = deepcopy(self.entries)
        entries[0]["guarded"] = 0
        with self.assertRaises(ValueError):
            review._join(self.source,entries,self.trials)
        for changed in (self.trials[:-1],self.trials+self.trials[:1],
                        [self.trials[0][::-1],*self.trials[1:]]):
            with self.assertRaises(ValueError):
                review._join(self.source,self.entries,changed)
        changed = deepcopy(self.trials)
        del changed[0][0][2]
        with self.assertRaises(ValueError):
            review._join(self.source,self.entries,changed)

    def test_missing_private_inputs_raise(self):
        with TemporaryDirectory() as path:
            with self.assertRaises((FileNotFoundError,ValueError)):
                review.collect(Path(path))


if __name__ == "__main__":
    unittest.main()
