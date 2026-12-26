from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
import unittest

from tools import stoneage_quest_request_delivery_restart as disk
from tools import stoneage_quest_request_jaruga_handoffs as audit


class JarugaHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs = audit.source.load_report()["observations"]
        cls.prior = tuple(r for r in audit.prior.cases() if r.key.startswith("jaruga/"))
        cls.steps = audit.route("jaruga-18-19")

    def test_only_empty_bag_route_and_prior_faults(self):
        self.assertEqual(audit.names(), ("jaruga-18-19",))
        self.assertEqual(len(self.prior), 12)
        summary = audit.summary()
        self.assertEqual(summary, json.loads(json.dumps(summary)))
        self.assertEqual(summary["counts"], dict(routes=1, steps=5, pages=10, changed=5, unchanged=0,
                                                failures=12, factory=6, insert=6, second_item=2))
        self.assertEqual(summary["overlap"], dict(delivery_faults_sha256=audit.prior.CASES_SHA256,
                                                 key_prefix="jaruga/", reused=12, new_observations=0))
        self.assertFalse(any(summary["limits"].values()))
        for bad in (True, 18, "loaded-12", "space-0", "4_factory_2", "jaruga-19-18"):
            with self.assertRaises(ValueError):
                audit.route(bad)

    def test_actor_and_physical_continuity(self):
        self.assertEqual(self.steps[0].before, audit.Start(level=15))
        self.assertEqual([s.site for s in self.steps], [3, 1, 2, 1, 3])
        self.assertEqual([s.commit_index for s in self.steps], [0, 0, 1, 1, 1])
        for left, right in zip(self.steps, self.steps[1:]):
            self.assertEqual((left.after, left.post_slots), (right.before, right.slots))
        _, _, middle, task19, task18 = self.steps
        self.assertEqual(middle.cleared, ())
        self.assertEqual(middle.post_slots, ((5, 2466), (6, 2463), (7, 2464)))
        self.assertEqual(task19.cleared, (7, 5, 6))
        self.assertEqual(task19.post_slots, ((5, 2465),))
        self.assertEqual(task18.cleared, ())
        self.assertEqual(task18.grants, ((6, 2467), (7, 2484)))
        self.assertEqual(task18.after, audit.Start((2465, 2467, 2484), end=(18, 19), level=15))

    def test_slot_five_changes_identity_only_on_the_fourth_step(self):
        name = audit.names()[0]
        payload = disk._image(name, self.steps[0].before, (), {})
        for number, step in enumerate(self.steps, 1):
            snapshot = disk.seq._decode(name, payload)
            payload = disk.encode(disk._stage(snapshot, step, number))
            origins = {s: n for s, n in zip((5, 6, 7), (1, 2, 3) if number < 4 else (4, 5, 5))}
            self.assertEqual(payload, disk._image(name, step.after, step.post_slots, origins))

    def test_failed_awards_do_not_become_successors(self):
        failures = audit.failed()
        self.assertEqual(Counter(i for _, i, *_ in failures), {0: 2, 1: 2, 2: 2, 3: 2, 4: 4})
        old = {r.key: r for r in self.prior}
        for name, index, fault, target, step in failures:
            parent = audit.route(name)[index]
            previous = old.pop(f"jaruga/{index}_{fault}_{target}")
            self.assertEqual((step.before, step.slots), (parent.before, parent.slots))
            self.assertEqual((step.after, step.post_slots), (previous.post, previous.post_slots))
            self.assertEqual(step.grants, parent.grants[:target-1])
            self.assertNotEqual(step.post_slots, parent.post_slots)
            if index < 3:
                self.assertEqual(step.before, step.after)
                self.assertEqual(step.replies, (4,) if index < 2 else (4, 1))
            elif index == 3:
                self.assertEqual(step.after, audit.Start(now=(18,), end=(19,), level=15))
                self.assertEqual(step.cleared, (7, 5, 6))
            else:
                self.assertEqual(step.after.end, (18, 19))
                self.assertEqual(step.cleared, ())
                self.assertEqual(step.post_slots, ((5, 2465), (6, 2467))[:target])
        self.assertEqual(old, {})

    def test_reject_slot_shifts_spliced_inputs_and_wrong_failure_index(self):
        for change in ("loaded", "truncated", "fake_debit", "reordered", "retained", "lost_slot",
                       "wrong_target", "wrong_fault", "wrong_phase", "extra_page"):
            obs = deepcopy(self.obs)
            rows, controls = obs["route"], obs["controls"]
            if change == "loaded":
                obs["route"] = obs["loaded"]["11"]
            elif change == "truncated":
                rows.pop()
            elif change == "fake_debit":
                rows[2]["cleared"] = [6]
            elif change == "reordered":
                rows[3]["cleared"] = [5, 6, 7]
            elif change == "retained":
                rows[4]["post"][0].pop(0)
            elif change == "lost_slot":
                controls["4_factory_2"]["post"][0][1][0] = 7
            elif change == "wrong_target":
                controls["4_insert_2"] = controls["4_insert_1"]
            elif change == "wrong_fault":
                controls["3_factory_1"] = controls["3_insert_1"]
            elif change == "wrong_phase":
                rows[0]["changes"][0][0] = True
            else:
                controls["1_insert_1"]["replies"].append(1)
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._bind(obs, self.prior)

    def test_reject_changed_prior_trace_or_duplicated_evidence(self):
        first, *rest = self.prior
        for earlier in (rest, [first, first, *rest], [replace(first, trace_sha256="0"*64), *rest],
                        [replace(first, before=replace(first.before, level=1)), *rest]):
            with self.assertRaises(ValueError):
                audit._bind(self.obs, earlier)


if __name__ == "__main__":
    unittest.main()
