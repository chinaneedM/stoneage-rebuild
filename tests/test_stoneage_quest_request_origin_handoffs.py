from copy import deepcopy
from dataclasses import replace
import unittest

from tools import stoneage_quest_request_origin_handoffs as qa
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_probe import Start


class OriginHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = qa.sequence.load_report()
        cls.baseline = qa.sequence.verify(source)
        cls.results = source["observation"]["origin"]["results"]

    def test_exact_scope_and_actor_continuity(self):
        self.assertEqual(qa.names(), ("origin-23", "origin-24"))
        self.assertEqual(qa.summary()["counts"], dict(routes=2, steps=20, pages=38, changed=16,
                                                      unchanged=4, failures=4, retries=4))
        self.assertFalse(any(qa.summary()["limits"].values()))
        for n in (23, 24):
            path = qa.route(f"origin-{n}")
            self.assertIs(type(path), tuple)
            self.assertTrue(all(type(step) is Step for step in path))
            self.assertEqual([s.site for s in path], [n, 1, 3, 2, 2, 1, 47-n, n, n, n])
            self.assertEqual([s.commit_index for s in path], [0, 0, 1, 1, 0, 1, -1, -1, 0, 0])
            self.assertEqual(path[0].before, Start(level=31))
            self.assertEqual(path[5].after, Start((2414, 1206), (n,), (7, 8), 31, 20))
            for a, b in zip(path, path[1:]):
                self.assertEqual((a.after, a.post_slots), (b.before, b.slots))
        for name in ("from23", "origin-25", "factory", 24, False, ["origin-23"]):
            with self.subTest(name=name), self.assertRaises(ValueError):
                qa.route(name)

    def test_two_unchanged_visits_then_cancel_and_retake(self):
        for name in qa.names():
            last, other, keep, cancel, refill = qa.route(name)[5:]
            self.assertEqual([s.replies for s in (other, keep, cancel, refill)], [(4,), (8, 1), (4, 1), (4, 1)])
            self.assertEqual(keep.headers, ((12, 232), (1, 231)))
            self.assertEqual(cancel.headers, keep.headers)
            self.assertEqual(refill.headers, ((12, 234), (1, 231)))
            for step in (other, keep):
                self.assertEqual((step.after, step.post_slots), (last.after, last.post_slots))
                self.assertFalse(step.grants or step.cleared)
            self.assertEqual(cancel.after.now, ())
            self.assertEqual(cancel.after.end, (7, 8))
            self.assertEqual(cancel.after.field17, refill.after.field17)
            self.assertEqual(refill.after.field17, 19)
            self.assertEqual(refill.after.now, last.after.now)
            self.assertEqual(refill.after.end, last.after.end)

    def test_same_template_different_physical_history(self):
        keep, second = qa.route("origin-23")[-2:]
        self.assertEqual(keep.cleared, ())
        self.assertEqual(second.grants, ((7, 2414),))
        self.assertEqual(second.post_slots, ((5, 2414), (6, 1206), (7, 2414)))
        path = qa.route("origin-24")
        removed, refill = path[-2:]
        self.assertEqual(removed.cleared, (5,))
        self.assertEqual(removed.post_slots, ((6, 1206),))
        self.assertEqual(refill.grants, ((5, 2414),))
        self.assertEqual(refill.post_slots, path[5].post_slots)
        self.assertNotEqual(refill.after, path[5].after)
        self.assertEqual(refill.after, replace(path[5].after, field17=19))

    def test_independent_failure_then_real_retry(self):
        self.assertEqual({r[:4] for r in qa.failed()},
                         {(name, 0, fault, 1) for name in qa.names() for fault in ("factory", "insert")})
        for name, index, fault, _, step in qa.failed():
            first = qa.route(name)[index]
            source = self.results[str(step.site)]
            failed, retry = source["failures"][fault]
            self.assertEqual((step.before, step.after, step.slots, step.post_slots),
                             (first.before, first.before, (), ()))
            self.assertEqual((step.commit_index, step.headers, step.replies), (0, ((12, 234),), (4,)))
            self.assertEqual(step.grants, ())
            self.assertEqual(failed["requested"], [2414])
            self.assertEqual(failed["inserted"], [])
            self.assertEqual(["insert"] in failed["changes"][0][1], fault == "insert")
            self.assertFalse(retry["decline"])
            self.assertTrue(source["route"][0]["decline"])
            self.assertEqual(retry["post"], source["route"][0]["post"])
            self.assertEqual(retry["inserted"], [5])

    def test_wrong_button_selection_and_slot_history(self):
        for issue in ("duplicate", "hole", "refill_slot", "flag", "field", "selection", "group",
                      "button", "page", "step_type", "wrong_branch", "missing_revisit"):
            result = deepcopy(self.results)
            before, keep, cancel, refill = result["24"]["reopen"]
            if issue == "duplicate":
                result["23"]["reopen"][-1]["post"][0].pop()
            elif issue == "hole":
                cancel["post"][0][0][0] = 5
            elif issue == "refill_slot":
                refill["inserted"] = [7]
            elif issue == "flag":
                cancel["post"][2].append(24)
            elif issue == "field":
                refill["post"][4] = 20
            elif issue == "selection":
                before["selected"][0] = [3, 1]
            elif issue == "group":
                refill["selected"][1][1] = True
            elif issue == "button":
                keep["replies"][0] = 4
            elif issue == "page":
                cancel["headers"][0] = [12, 234]
            elif issue == "step_type":
                result["23"]["route"][5]["changes"][0][0] = 2.0
            elif issue == "wrong_branch":
                result["24"]["route"] = result["23"]["route"]
            else:
                result["24"]["reopen"].pop()
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                qa._bind(result, self.baseline)

    def test_no_invented_recovery_or_branch_substitution(self):
        for issue in ("missing", "swapped", "main", "no_insert", "failed_advance", "wrong_phase", "other_origin"):
            result = deepcopy(self.results)
            data = result["23"]
            pair = data["failures"]["insert"]
            if issue == "missing":
                pair.pop()
            elif issue == "swapped":
                pair[0] = data["failures"]["factory"][0]
            elif issue == "main":
                pair[1] = data["route"][0]
            elif issue == "no_insert":
                pair[1]["inserted"] = []
            elif issue == "failed_advance":
                pair[0]["post"][1] = [23]
            elif issue == "wrong_phase":
                pair[0]["changes"][0][0] = 0
            else:
                pair[1] = result["24"]["failures"]["insert"][1]
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                qa._bind(result, self.baseline)


if __name__ == "__main__":
    unittest.main()
