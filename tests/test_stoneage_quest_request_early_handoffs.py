from collections import Counter
from copy import deepcopy
from dataclasses import replace
import unittest

from tools import stoneage_quest_request_early_handoffs as qa
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_probe import Start


class EarlyHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.one = qa.first.load_report()["observations"]
        cls.both = qa.chain.load_report()["observation"]
        cls.prior = qa.faults.cases()

    def test_only_two_empty_bag_histories(self):
        self.assertEqual(qa.names(), ("early-1", "early-3-5"))
        self.assertEqual(qa.summary()["counts"], dict(routes=2, steps=7, pages=18, changed=7, unchanged=0,
                                                     failures=10, overlap_with_46=10))
        self.assertFalse(any(qa.summary()["limits"].values()))
        for key in ("early-3", "early-5", "early-14", "early-1-3-5", 1, True, ["early-1"]):
            with self.subTest(key=key), self.assertRaises(ValueError):
                qa.route(key)
        for name in qa.names():
            plan = qa.route(name)
            self.assertEqual((plan[0].before, plan[0].slots), (Start(), ()))
            self.assertTrue(all(type(s) is Step for s in plan))
            for a, b in zip(plan, plan[1:]):
                self.assertEqual((a.after, a.post_slots), (b.before, b.slots))
        self.assertNotEqual(qa.route("early-1")[-1].after, qa.route("early-3-5")[0].before)

    def test_first_six_reply_grant_and_last_confirmation(self):
        first, middle, final = qa.route("early-1")
        self.assertEqual((first.site, middle.site, final.site), (1, 2, 1))
        self.assertEqual((first.commit_index, middle.commit_index, final.commit_index), (0, 5, 1))
        self.assertEqual(first.after, Start(now=(1,)))
        self.assertEqual(middle.headers, ((32, 235), (12, 235), (32, 430), (32, 430), (32, 430), (1, 430)))
        self.assertEqual(middle.replies, (32, 4, 32, 32, 32, 1))
        self.assertEqual(middle.grants, ((5, 2401),))
        self.assertEqual(final.cleared, (5,))
        self.assertEqual(final.grants, ((5, 2427),))
        self.assertEqual(final.after, Start((2427,), end=(1,)))
        self.assertEqual(qa.summary()["independent_loads"], [14, 15])

    def test_chain_reuses_an_actor_without_combining_windows(self):
        take, hand, again, reward = qa.route("early-3-5")
        self.assertEqual((take.site, hand.site, again.site, reward.site), (2, 1, 1, 2))
        self.assertEqual([s.commit_index for s in (take, hand, again, reward)], [0, 1, 0, 1])
        self.assertEqual(take.grants, ((5, 2416),))
        self.assertEqual((hand.cleared, hand.grants, hand.after), ((5,), (), Start(end=(3,))))
        self.assertEqual(again.grants, ((5, 2423),))
        self.assertEqual(reward.cleared, (5,))
        self.assertEqual(reward.after, Start((2448,), end=(3, 5)))
        self.assertEqual(qa.summary()["post_5_contacts"], ["return", "_rand"])
        self.assertTrue(all(not row["headers"] and not row["replies"] for row in self.both["main"][4:]))

    def test_every_failure_is_already_in_the_46(self):
        self.assertEqual(len(self.prior), 46)
        old = {case.key: case for case in self.prior if case.key.startswith(("first/", "chain/"))}
        self.assertEqual(len(old), 10)
        self.assertEqual(Counter(c.outcome for c in old.values()), dict(unchanged=6, cleared_and_finished=4))
        for name, index, fault, target, step in qa.failed():
            key = f"first/{index}_{fault}" if name == "early-1" else f"chain/{index}-{fault}"
            case = old.pop(key)
            parent = qa.route(name)[index]
            self.assertEqual((case.fault, case.target), (fault, target))
            self.assertEqual((step.before, step.slots), (case.before, case.slots))
            self.assertEqual((step.after, step.post_slots), (case.post, case.post_slots))
            self.assertEqual((step.site, step.before, step.commit_index),
                             (parent.site, parent.before, parent.commit_index))
            self.assertEqual(step.grants, ())
            self.assertNotEqual(step.after, parent.after)
            self.assertEqual(step.replies, parent.replies[:step.commit_index+1])
        self.assertFalse(old)

    def test_reject_page_drift_or_substitution(self):
        for label in ("short", "site", "wrong_order", "early", "typed", "loaded", "full", "cross", "extra",
                      "terminal", "invented_reply", "false_return", "loss"):
            one, both = deepcopy(self.one), deepcopy(self.both)
            first, chain = one["route"], both["main"]
            if label == "short":
                first[1]["replies"].pop()
            elif label == "site":
                first[1]["selected"][0] = [3, 2]
            elif label == "wrong_order":
                first[1]["headers"].reverse()
            elif label == "early":
                first[1]["changes"][0][0] = 5
            elif label == "typed":
                chain[0]["changes"][0][0] = True
            elif label == "loaded":
                one["route"] = one["loaded"]["14"]
            elif label == "full":
                one["loaded"]["15"].append(first[2])
            elif label == "cross":
                chain[1], chain[2] = chain[2], chain[1]
            elif label == "extra":
                chain[3]["extra"] = []
            elif label == "terminal":
                chain[4]["post"][0] = []
            elif label == "invented_reply":
                chain[4]["replies"] = [4]
            elif label == "false_return":
                chain[5]["stop"] = "return"
            else:
                both["controls"]["3-insert"]["post"] = chain[3]["post"]
            with self.subTest(label=label), self.assertRaises(ValueError):
                qa._bind(one, both, self.prior)

    def test_a_fault_needs_the_full_actor_and_source(self):
        pos = next(i for i, c in enumerate(self.prior) if c.key == "first/2_insert")
        case = self.prior[pos]
        for change in (dict(before=replace(case.before, field17=19)), dict(before=Start((2401,))),
                       dict(script=qa.first.PATHS[2]), dict(slots=((6, 2401),)), dict(trace_sha256=""),
                       dict(fault="factory"), dict(target=2), dict(post=None), dict(post_slots=((5, 2427),))):
            rows = list(self.prior)
            rows[pos] = replace(case, **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                qa._bind(self.one, self.both, rows)


if __name__ == "__main__":
    unittest.main()
