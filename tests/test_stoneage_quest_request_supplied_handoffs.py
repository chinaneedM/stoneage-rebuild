from copy import deepcopy
from itertools import permutations
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_supplied_handoffs as trial


class PreloadedInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = trial._load(trial.NAME, trial.BLOB)
        trial._verify(cls.doc)

    def test_all_six_orders_follow_templates_not_positions(self):
        with patch.object(trial, "sources", side_effect=AssertionError("private path used")):
            result = trial.summary()
        self.assertEqual([result[k] for k in ("profiles", "attempts", "failed_grants", "pages")],
                         [8, 24, 16, 39])
        self.assertFalse(any(result["limits"].values()))
        for i, ids in enumerate(permutations((2428, 2429, 2430))):
            ask, hand = trial.route(f"supplied-13-{i}")
            self.assertEqual(ask.before.ids, ids)
            self.assertEqual(ask.grants, ((8, 2431),))
            self.assertEqual(ask.after, hand.before)
            self.assertEqual(ask.post_slots, hand.slots)
            self.assertEqual([dict(hand.slots)[k] for k in hand.cleared], [2428, 2429, 2430, 2431])
            self.assertEqual(hand.after, trial.Start((2450,), end=(13,), level=16))

    def test_39_and_40_have_one_actor_in_each_trial(self):
        for number, before, ready, cleared, reward, replies in (
                (39, (2698,), (2698, 2699), (5, 6), 2701, (4, 32, 32, 1)),
                (40, (2706,), (2706,), (5,), 2707, (4, 1))):
            ask, hand = trial.route("supplied-" + str(number))
            self.assertEqual(ask.before, trial.Start(before, end=(4,)))
            self.assertEqual(ask.after, trial.Start(ready, (number,), (4,)))
            self.assertEqual(hand.before, ask.after)
            self.assertEqual(hand.slots, ask.post_slots)
            self.assertEqual((hand.cleared, hand.replies), (cleared, replies))
            self.assertEqual(hand.commit_index, len(replies)-1)
            self.assertEqual(hand.after, trial.Start((reward,), end=(4, number), field17=21))
        independent = trial.ruri.load_report()["observations"]["independent"]
        self.assertEqual(independent["cleared"], [6, 5])
        self.assertNotEqual(trial.ruri.STATES[2], trial.route("supplied-39")[1].before)

    def test_failed_hand_ins_have_completion_but_no_reward(self):
        self.assertEqual(len(trial.failed()), 16)
        for name, index, fault, target, step in trial.failed():
            ask, complete = trial.route(name)
            self.assertEqual((index, target), (1, 1))
            self.assertIn(fault, ("factory", "insert"))
            self.assertEqual((step.before, step.slots), (ask.after, ask.post_slots))
            self.assertEqual((step.cleared, step.after.end), (complete.cleared, complete.after.end))
            self.assertFalse(step.grants or step.post_slots or step.after.ids)

    def test_reject_every_changed_column_and_unbound_start(self):
        data = deepcopy(self.doc["trials"])
        for trials in data.values():
            for pair in trials.values():
                for contact in pair:
                    for record in (contact, contact["result"]):
                        for key, original in record.items():
                            record[key] = None
                            with self.assertRaises(ValueError):
                                trial._bind(data)
                            record[key] = original
        self.assertEqual(data, self.doc["trials"])
        data["supplied-13-0"]["complete"][1] = data["supplied-13-1"]["complete"][1]
        with self.assertRaises(ValueError):
            trial._bind(data)

    def test_cross_attempt_replacement_cannot_hide_a_fault(self):
        data = deepcopy(self.doc["trials"])
        trials = data["supplied-40"]
        trials["factory"], trials["insert"] = trials["insert"], trials["factory"]
        with self.assertRaises(ValueError):
            trial._bind(data)
        for wrong in (13, False, "supplied-13-6", "supplied-65"):
            with self.assertRaises(ValueError):
                trial.route(wrong)
