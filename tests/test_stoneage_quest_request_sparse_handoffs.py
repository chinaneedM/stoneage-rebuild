from copy import deepcopy
from dataclasses import replace
import unittest

from tools import stoneage_quest_request_delivery_restart as disk
from tools import stoneage_quest_request_sparse_handoffs as audit


class SparseHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.source.load_report()["observations"]["controls"]

    def test_one_return_per_supplied_bag(self):
        self.assertEqual(audit.names(), ("space-0", "space-1", "space-2"))
        self.assertEqual(audit.failed(), ())
        for free, name in enumerate(audit.names()):
            step, = audit.route(name)
            self.assertEqual((step.site, step.replies, step.commit_index), (1, (4, 1), 1))
            self.assertEqual((step.cleared, step.grants), ((7, 5, 6), ((5, 2465),)))
            self.assertEqual((step.after.now, step.after.end, step.after.level, step.after.field17),
                             ((18,), (19,), 15, 20))
            self.assertEqual(step.slots[:3], ((5, 2466), (6, 2463), (7, 2464)))
            fillers = tuple((i, 2479) for i in range(8, 20-free))
            self.assertEqual(step.slots[3:], fillers)
            self.assertEqual(step.post_slots, ((5, 2465), *fillers))
        for name in ("4_space_2", "space-3", "3_factory_1", True, 0):
            with self.assertRaises(ValueError):
                audit.route(name)

    def test_template_equality_is_not_a_physical_handoff(self):
        doc = audit.summary()
        self.assertEqual((doc["comparisons"], doc["physical_matches"]), (9, 0))
        self.assertEqual(doc["packed_only"], [["space-0", "4_space_2"]])
        self.assertFalse(any(doc["limits"].values()))
        step, = audit.route("space-0")
        final, = [s for k, _, s, *_ in audit.source.controls() if k == "4_space_2"]
        self.assertEqual(step.after, final)
        self.assertEqual(audit._matches(step, final), (False, True))
        self.assertEqual(set(dict(step.post_slots)) - set(range(5, 18)), {18, 19})
        for changed in (replace(final, level=1), replace(final, field17=21),
                        replace(final, now=()), replace(final, end=())):
            self.assertEqual(audit._matches(step, changed), (False, False))

    def test_local_codec_preserves_origins_and_does_not_fill_holes(self):
        for name in audit.names():
            step, = audit.route(name)
            original = disk._image(name, step.before, step.slots, {})
            draft = disk._stage(disk.seq._decode(name, original), step, 1)
            payload = disk.encode(draft)
            self.assertEqual(payload, disk._image(name, step.after, step.post_slots, {5: 1}))
            bag = disk.seq._decode(name, payload).session.player_state.inventory
            self.assertNotIn(disk.seq._slot(6), bag)
            self.assertNotIn(disk.seq._slot(7), bag)
            for slot, template in step.post_slots:
                item = bag[disk.seq._slot(slot)]
                self.assertEqual(item.template_id.value, template)
                self.assertEqual(item.view, disk._origin(slot, int(slot == 5)))

    def test_reject_packed_slots_reordered_debits_and_incomplete_rewards(self):
        step, = audit.route("space-0")
        for change in (dict(post=audit.source._post(step.after)), dict(cleared=[5, 6, 7]),
                       dict(inserted=[]), dict(selected=[[True, 1]] * 3), dict(stop="_rand")):
            rows = dict(self.rows)
            rows["3_space_0"] = dict(rows["3_space_0"], **change)
            with self.assertRaises(ValueError):
                audit._bind(rows)
        rows = deepcopy(self.rows)
        rows["3_space_2"]["post"][0][1][0] = 9
        with self.assertRaises(ValueError):
            audit._bind(rows)

    def test_final_controls_are_independent_even_when_finished(self):
        one = self.rows["4_space_1"]
        self.assertEqual((one["requested"], one["inserted"], one["post"][2]),
                         ([2467, 2484], [19], [18, 19]))
        for tag, change in (("4_space_0", dict(requested=[2467])),
                            ("4_space_1", dict(inserted=[18, 19])),
                            ("4_space_2", dict(cleared=[5]))):
            rows = dict(self.rows)
            rows[tag] = dict(rows[tag], **change)
            with self.assertRaises(ValueError):
                audit._bind(rows)
        rows = dict(self.rows)
        del rows["4_space_1"]
        with self.assertRaises(ValueError):
            audit._bind(rows)


if __name__ == "__main__":
    unittest.main()
