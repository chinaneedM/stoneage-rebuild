from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_cleanup_flags as flags


class CleanupFlagTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior = flags.prior.report()
        cls.doc, cls.rows = flags.collect()
        cls.obs = cls.doc["observations"]
        cls.matrix = dict(zip(flags._keys(), cls.obs, strict=True))

    def test_four_operands_and_two_guard_states(self):
        self.assertEqual({row["flag"] for row in self.rows}, {2,13,18,19})
        self.assertEqual(len({(row["script"],row["ordinal"],row["field30"],row["guarded"])
                              for row in self.rows}), 14)
        self.assertEqual(self.doc["summary"], dict(sections=5,groups=7,confirmed_inputs=14,
            unique_actor_inputs=8,helpers=72,reader_checks=864,attempts=96,accepted=48,
            refused=48,partial_controls=16,confirmed_caller_returns=0,writable_sections=0))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_confirmation_uses_end_only_and_preserves_neighbors(self):
        for row in self.rows:
            initial = [[6],[17]] if row["guarded"] else [[],[]]
            before = [initial[0],sorted(initial[1]+[row["flag"]])]
            a, b = (row["trials"][k] for k in ("accept_end","refuse_end"))
            self.assertEqual(a,dict(before=before,after=initial,writes=[["end",1]]))
            self.assertEqual(b,dict(before=before,after=before,writes=[["end",0]]))

    def test_first_refusal_does_not_prevent_second_request(self):
        for row in self.rows:
            active = [6] if row["guarded"] else []
            complete = [17] if row["guarded"] else []
            before = [sorted(active+[row["flag"]]),sorted(complete+[row["flag"]])]
            for mode, a, b in (("accept_both",1,1),("refuse_second",1,0),
                               ("refuse_now",0,1),("refuse_both",0,0)):
                self.assertEqual(row["trials"][mode],dict(before=before,
                    after=[active if a else before[0],complete if b else before[1]],
                    writes=[["now",a],["end",b]]))

    def test_absent_bits_are_never_requested(self):
        for target in flags.FLAGS:
            for guard in (False,True):
                empty = self.matrix[target,guard,"empty"]
                self.assertEqual([e[0] for e in empty["events"]],["read","read"])
                self.assertEqual(empty["before"],empty["after"])
                for key in ("accept_now","refuse_only_now"):
                    row = self.matrix[target,guard,key]
                    self.assertEqual([e[1] for e in row["events"] if e[0]=="write"],["now"])
                    self.assertEqual(row["after"][1],empty["before"][1])
                    self.assertEqual(row["after"],empty["after"] if key=="accept_now" else row["before"])

    def test_reject_truncated_reordered_or_substituted_observations(self):
        changed = deepcopy(self.obs)
        changed[0], changed[1] = changed[1], changed[0]
        for obs in (self.obs[:-1],self.obs+self.obs[:1],changed):
            with self.assertRaises(ValueError):
                flags._join(self.prior,obs)
        modified = deepcopy(self.prior)
        modified["entries"][0]["cases"][0]["phases"]["confirm"][5] = 2
        with self.assertRaises(ValueError):
            flags._join(modified,self.obs)

    def test_fail_closed_on_wrong_label_ack_or_removed_sentinel(self):
        key = 19, True, "refuse_now"
        for field, delta in (("events", lambda x:x[2].__setitem__(1,"end")),
                             ("events", lambda x:x[2].__setitem__(3,False)),
                             ("events", lambda x:x.pop(3)),
                             ("after", lambda x:x[1].remove(17)),
                             ("after", lambda x:x[0].remove(19))):
            row = deepcopy(self.matrix[key])
            delta(row[field])
            with self.assertRaises(ValueError):
                flags._verified(*key,row)

    def test_private_request_does_not_fall_back_to_receipt(self):
        with TemporaryDirectory() as root:
            with self.assertRaises((FileNotFoundError,ValueError)):
                flags.collect(Path(root))


if __name__ == "__main__":
    unittest.main()
