from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_handoff_reoffers as reoffers


class Reoffers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = list(reoffers._cases())
        cls.forks = reoffers._bind(cls.cases)

    def test_exact_contact_and_reply_offset(self):
        pages = reoffers.confirmed()
        self.assertIsInstance(pages, frozenset)
        self.assertEqual(pages, {("origin-23", 9, 0), ("origin-24", 9, 0), ("last-slot", 0, 1),
                                 ("space-0", 0, 0), ("space-1", 0, 0), ("space-2", 0, 0)})
        self.assertEqual(self.forks[-1][5:8], [[[2, 1], None, None], [[32, 234], [12, 234]], [32, 8]])
        self.assertTrue(all(r[4] == r[8] and r[7][-1] == 8 for r in self.forks))

    def test_exact_physical_inputs(self):
        a, b, *other = [r[4] for r in self.forks]
        self.assertEqual(a, [((5, 2414), (6, 1206)), (), (7, 8), 31, 19])
        self.assertEqual(b, [((6, 1206),), (), (7, 8), 31, 19])
        self.assertEqual([len(v[0]) for v in other], [15, 14, 13, 14])
        self.assertEqual([v[1] for v in other], [(18, 19)]*3+[()])

    def test_cannot_exchange_histories_or_repack_slots(self):
        for changed in (self.cases[:-1], self.cases[::-1], [self.cases[0], *self.cases[:-1]]):
            with self.assertRaises(ValueError):
                reoffers._bind(changed)
        for choice, index, key, value in ((1, 8, "post", self.cases[0][-1][8]["post"]),
                                          (2, 0, "decline", True), (5, 0, "selected", [[1, 1]])):
            cases = list(self.cases)
            *fields, rows = cases[choice]
            changed = deepcopy(rows)
            changed[index][key] = value
            cases[choice] = (*fields, changed)
            with self.assertRaises(ValueError):
                reoffers._bind(cases)

    def test_decline_must_close_without_even_a_transient_write(self):
        phase = dict(state=[], stop="return", ops=[], header=None, checks=[], returns={}, response=8,
                     requested=[], inserted=[], cleared=[])
        trace = dict(phases=[dict(phase, header=[0, 12, 234]), dict(phase, response=4)], cancel=phase)
        original = dict(reoffers.compact(trace), decline=False)
        self.assertEqual(reoffers._fork(trace, original, 0, [])[2], [8])
        for edit in (dict(header=[0, 1, 231]), dict(state=[1]), dict(ops=[[1]]),
                     dict(requested=[1]), dict(stop="_rand")):
            with self.assertRaises(ValueError):
                reoffers._fork(dict(trace, cancel=dict(phase, **edit)), original, 0, [])

    def test_no_private_result_without_pinned_files(self):
        with TemporaryDirectory() as root, self.assertRaisesRegex(ValueError, "missing or external"):
            reoffers.private_check(root)


if __name__ == "__main__":
    unittest.main()
