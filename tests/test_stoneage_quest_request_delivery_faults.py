from collections import Counter
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import unittest

from tools import stoneage_quest_request_delivery_faults as audit


class DeliveryFaults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.cases()
        cls.index = {r.key: r for r in cls.rows}
        cls.inputs = {args[0]: args for args in audit._controls()}

    def test_exact_scope_and_no_writes(self):
        self.assertIsInstance(self.rows, tuple)
        self.assertEqual(set(self.index), set(self.inputs))
        self.assertEqual(Counter(k.split("/")[0] for k in self.index),
                         dict(chain=6, first=4, sink=4, collections=8, jaruga=12, garuna=12))
        self.assertEqual(audit.summary(), dict(
            cases=46, returned=42, faults=dict(factory=23, insert=23),
            outcomes=dict(unchanged=20, cleared_and_finished=14, cleared_only=4,
                          finished_without_debit=4, service_stop=4),
            returned_cleared_slots=28, stopped_cleared_slots=10, inserted_before_failure=2,
            finished=18, cleared_now=18, writable=0))
        self.assertFalse(any(r.write_allowed for r in self.rows))
        with self.assertRaises(FrozenInstanceError):
            self.rows[0].post = self.rows[0].before

    def test_attempts_and_actual_inventory(self):
        for r in self.rows:
            with self.subTest(key=r.key):
                self.assertEqual(r.slots, tuple(enumerate(r.before.ids, 5)))
                self.assertEqual(r.calls.count(("create",)), r.target)
                self.assertEqual(r.calls.count(("insert",)), r.target - (r.fault == "factory"))
                self.assertEqual(r.calls.count(("remove",)), len(r.debits))
                self.assertEqual(len(r.credits), r.target - 1)
                if r.post is None:
                    continue
                bag = dict(r.slots)
                for slot, template in r.debits:
                    self.assertEqual(bag.pop(slot), template)
                for slot, template in r.credits:
                    self.assertNotIn(slot, bag)
                    bag[slot] = template
                self.assertEqual(r.post_slots, tuple(sorted(bag.items())))
                self.assertEqual(tuple(enumerate(r.post.ids, 5)), r.post_slots)
                self.assertEqual(r.finished, r.cleared_now)
                self.assertEqual(r.before.level, r.post.level)
                if r.outcome == "unchanged":
                    self.assertEqual(r.before, r.post)

    def test_material_loss_and_completion_are_independent(self):
        lost = [r for r in self.rows if r.outcome == "cleared_and_finished"]
        self.assertEqual(Counter(r.finished[0] for r in lost), {n: 2 for n in (1, 5, 13, 19, 25, 26, 40)})
        self.assertTrue(all(r.cleared and not r.credits for r in lost))
        for fault in ("factory", "insert"):
            self.assertEqual(self.index[f"collections/13/delivery_{fault}"].cleared, (6, 7, 8, 5))
            self.assertEqual(self.index[f"jaruga/3_{fault}_1"].cleared, (7, 5, 6))
            self.assertEqual(self.index[f"sink/final_{fault}"].post,
                             audit.Start(end=(4, 40), field17=21))
            for prior, event, item in ((23, 25, 2499), (24, 26, 2500)):
                row = self.index[f"garuna/{event}/1_{fault}"]
                self.assertEqual(row.debits, ((6, item),))
                self.assertEqual(row.post, audit.Start((2414,), (event,), (prior,), 31))
                self.assertEqual(row.outcome, "cleared_only")

    def test_second_failure_preserves_first_award_and_original_material(self):
        for fault in ("factory", "insert"):
            first = self.index[f"jaruga/4_{fault}_1"]
            second = self.index[f"jaruga/4_{fault}_2"]
            for row in (first, second):
                self.assertEqual(row.outcome, "finished_without_debit")
                self.assertEqual(row.debits, ())
                self.assertEqual(row.post_slots[0], (5, 2465))
                self.assertEqual(row.finished, (18,))
                self.assertEqual(row.post.end, (18, 19))
            self.assertEqual(first.requested, (2467,))
            self.assertEqual(first.credits, ())
            self.assertEqual(second.requested, (2467, 2484))
            self.assertEqual(second.credits, ((6, 2467),))
            self.assertNotIn(2484, second.post.ids)

    def test_warp_exposes_calls_only(self):
        stopped = [r for r in self.rows if r.stop == audit.SERVICE]
        self.assertEqual(len(stopped), 4)
        for r in stopped:
            self.assertIsNone(r.post)
            self.assertIsNone(r.post_slots)
            self.assertIsNone(r.finished)
            self.assertIsNone(r.cleared_now)
            self.assertEqual(r.outcome, "service_stop")
            if r.key.startswith("collections/45/"):
                self.assertEqual(r.cleared, (5, 6, 7, 8, 9))
                self.assertEqual(r.calls[-2:], (("clear", 45), ("finish", 45)))
            else:
                self.assertTrue(r.key.startswith("sink/service/"))
                self.assertEqual(r.cleared, ())
                self.assertNotIn(("finish", 40), r.calls)

    def test_reject_relabelled_attempts_and_forged_post(self):
        *args, row = self.inputs["jaruga/4_insert_2"]
        for changes in (dict(inserted=[]), dict(inserted=[5]), dict(requested=[2467]),
                        dict(cleared=[5]), dict(post=[[[6, 2467]], [], [18, 19], 15, 20])):
            with self.assertRaises(ValueError):
                audit._project(*args, dict(row, **changes))
        for fault, target in (("factory", 2), ("insert", 1), ("insert", True)):
            with self.assertRaises(ValueError):
                audit._project(*args[:3], fault, target, row)
        *args, row = self.inputs["collections/45/delivery_factory"]
        for changes in (dict(post=None), dict(post=[[], [], [45], 60, 20]),
                        dict(stop="return"), dict(calls=row["calls"][:-1])):
            with self.assertRaises(ValueError):
                audit._project(*args, dict(row, **changes))

    def test_reject_duplicate_slot_and_actor_or_phase_changes(self):
        *args, row = self.inputs["collections/13/delivery_insert"]
        for changes in (dict(cleared=[6, 7, 7, 5]), dict(cleared=[6, 7, 8, 9]),
                        dict(changes=[[1, row["changes"][0][1]]])):
            with self.assertRaises(ValueError):
                audit._project(*args, dict(row, **changes))
        *args, row = self.inputs["first/2_factory"]
        for i, value in enumerate(([[5, 2401]], [1], [], True, 21)):
            forged = deepcopy(row)
            forged["post"][i] = value
            with self.assertRaises(ValueError):
                audit._project(*args, forged)

    def test_reject_missing_repeated_or_substituted_controls(self):
        row, *rest = self.rows
        for changed in (tuple(rest), (row, row, *rest), (rest[0], *rest),
                        (replace(row, before=replace(row.before, level=2)), *rest),
                        (replace(row, trace_sha256=rest[0].trace_sha256), *rest),
                        (replace(row, script="wrong"), *rest)):
            with self.assertRaises(ValueError):
                audit._verify(changed)


if __name__ == "__main__":
    unittest.main()
