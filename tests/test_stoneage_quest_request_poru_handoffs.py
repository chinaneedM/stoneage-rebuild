from copy import deepcopy
import unittest

from tools import stoneage_quest_request_delivery_restart as disk
from tools import stoneage_quest_request_poru_handoffs as audit


class SuppliedPoru(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.source.load_report()
        cls.data = cls.doc["observations"]["65"]
        cls.steps = audit.route("supplied-65")

    def test_scope_and_source_boundaries(self):
        self.assertEqual(audit.names(), ("supplied-65",))
        result = audit.summary()
        self.assertEqual(result["counts"], dict(routes=1, steps=3, pages=5, changed=2, unchanged=1,
                                                failures=2, factory=1, insert=1))
        self.assertEqual(result["delivery"], "independent")
        self.assertIs(result["request_closed"], False)
        self.assertEqual(result["site"], "center_missing_time")
        self.assertFalse(any(result["limits"].values()))
        for name in ("65", "request", "empty", "first", "second", "refill", "factory", 65, True):
            with self.assertRaises(ValueError):
                audit.route(name)
        bad = deepcopy(self.doc)
        bad["sources"]["request_closed"][-1] = True
        with self.assertRaises(ValueError):
            audit._sources(bad)

    def test_two_supplied_materials_share_the_delivery_bag(self):
        ask, hand, repeat = self.steps
        self.assertEqual(ask.before, audit.Start((18551, 18552), (64,), (63,)))
        self.assertEqual(ask.slots, ((5, 18551), (6, 18552)))
        self.assertEqual(ask.slots, ask.post_slots)
        self.assertEqual(ask.grants, ())
        self.assertEqual((ask.after, ask.post_slots), (hand.before, hand.slots))
        self.assertEqual(hand.before.now, (64, 65))
        self.assertEqual((hand.cleared, hand.grants), ((5, 6), ((5, 18553),)))
        self.assertEqual(hand.after, audit.Start((18553,), (64,), (63, 65)))
        self.assertEqual((hand.after, hand.post_slots), (repeat.before, repeat.slots))
        self.assertEqual((repeat.after, repeat.post_slots), (repeat.before, repeat.slots))
        self.assertEqual((repeat.headers, repeat.replies), (((4, 231),), (4,)))
        self.assertEqual([s.commit_index for s in self.steps], [0, 1, -1])

    def test_slot_five_replaced_once_and_revisit_image_unchanged(self):
        name = audit.names()[0]
        images = [disk._image(name, audit.ENTRY, self.steps[0].slots, {})]
        for i, step in enumerate(self.steps, 1):
            snapshot = disk.seq._decode(name, images[-1])
            payload = disk.encode(disk._stage(snapshot, step, i))
            self.assertEqual(payload, disk._image(name, step.after, step.post_slots, {} if i == 1 else {5: 2}))
            images.append(payload)
        self.assertEqual(images[2], images[3])
        self.assertEqual(len(set(images)), 3)

    def test_both_faults_lose_the_materials_without_a_reward(self):
        hand = self.steps[1]
        self.assertEqual({row[2] for row in audit.failed()}, {"factory", "insert"})
        for name, index, _, target, step in audit.failed():
            self.assertEqual((name, index, target), ("supplied-65", 1, 1))
            self.assertEqual((step.before, step.slots), (hand.before, hand.slots))
            self.assertEqual((step.cleared, step.grants, step.post_slots), ((5, 6), (), ()))
            self.assertEqual(step.after, audit.Start((), (64,), (63, 65)))
            self.assertNotEqual(step.after, hand.after)

    def test_no_unobserved_service_return_or_implicit_first_item(self):
        starts = self.doc["service_inputs"]
        stops = self.data["service_stops"]
        self.assertEqual(starts["first"][0], [])
        self.assertEqual(starts["second"][0], [[5, 18551]])
        for key in ("first", "second"):
            self.assertNotIn("post", stops[key])
            self.assertEqual(stops[key]["stop"], "_NPC_EventWarpNpc")
            changed = deepcopy(stops)
            changed[key]["post"] = self.data["preloaded"]["post"]
            with self.assertRaises(ValueError):
                audit._boundaries(starts, changed)
        with self.assertRaises(ValueError):
            audit._boundaries(dict(starts, second=starts["first"]), stops)

    def test_reject_mixing_other_branches_or_inventing_a_revisit(self):
        for change in ("empty", "same_post", "refill", "reorder", "false_commit", "no_page",
                       "swapped_fault", "missing_fault"):
            data = deepcopy(self.data)
            if change == "empty":
                data["preloaded"] = data["request"]
            elif change == "same_post":
                data["preloaded"] = data["controls"]["both_at_aux"]
            elif change == "refill":
                data["repeat"] = data["controls"]["refill"]
            elif change == "reorder":
                data["independent"]["cleared"].reverse()
            elif change == "false_commit":
                data["preloaded"]["changes"][0][0] = True
            elif change == "no_page":
                data["repeat"]["headers"] = []
            elif change == "swapped_fault":
                data["controls"]["factory"] = data["controls"]["insert"]
            else:
                del data["controls"]["insert"]
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._bind(data)


if __name__ == "__main__":
    unittest.main()
