"""Capacity comparisons count histories, physical actors and terminal actors separately."""
from collections import Counter
from unittest import TestCase

from tools import stoneage_quest_request_quartet_capacity as cap


class QuartetCapacityTests(TestCase):
    def test_scope_and_vacancy_boundaries(self):
        doc = cap.report()
        self.assertFalse(any(doc["limits"].values()))
        self.assertTrue(doc["first_free_test_double"])
        self.assertEqual(doc["summary"], dict(histories=696, inputs=590, terminals=589,
            outcomes=dict(finished_9=559, held_9=120, held_12=17), contacts=2691, replies=5519,
            cleared=1330, inserted=3219, changes=2554))
        results = Counter()
        for (used, holes), steps in cap.plans().items():
            last = steps[-1]
            outcome = 0 if last.commit_index >= 0 else last.site
            results[used, len(holes), outcome] += 1
            if outcome:
                self.assertEqual((last.after, last.post_slots), (last.before, last.slots))
                self.assertFalse(last.grants or last.cleared)
            else:
                self.assertEqual(last.after.now, ())
                self.assertEqual(last.after.end, (4, 9, 10, 11, 12))
                self.assertEqual(last.after.field17, 21)
        self.assertEqual(results, {
            (13, 0, 9): 1, (13, 1, 0): 13,
            (14, 0, 12): 1, (14, 1, 9): 14, (14, 2, 0): 91,
            (15, 0, 12): 1, (15, 1, 12): 15, (15, 2, 9): 105, (15, 3, 0): 455})

    def test_preserve_nonconsecutive_slots_at_every_contact(self):
        for (used, holes), steps in cap.plans().items():
            filler = [(i, 2479) for i in range(5, used+5) if i not in holes]
            for step in steps:
                self.assertEqual([p for p in step.slots if p[1] == 2479], filler)
                self.assertEqual([p for p in step.post_slots if p[1] == 2479], filler)
            if used == 13:
                self.assertEqual([p for p in steps[-1].post_slots if p[1] in (2421, 1052)],
                                 [(18, 2421), (19, 1052)])
            elif len(steps) == 4:
                empty = holes + ((19,) if used == 14 else ())
                a, b = empty[:2]
                self.assertEqual(steps[0].grants, ((a, 2419), (b, 2420)))
                self.assertEqual((steps[1].cleared, steps[1].grants), ((b,), ((b, 1052),)))
                self.assertEqual((steps[2].cleared, steps[2].grants), ((a,), ((a, 2421),)))
                self.assertEqual(steps[3].grants, ((empty[2], 1357),) if len(empty) == 3 else ())

    def test_equal_actors_do_not_collapse_owners(self):
        plans = cap.plans()
        for holes in cap._cases(14):
            left, right = plans[14, holes], plans[15, holes+(19,)]
            self.assertEqual(left, right)
            self.assertIsNot(left[0], right[0])
        held = [plans[key][-1] for key in ((13, ()), (14, (18,)), (15, (18, 19)))]
        self.assertEqual(held[0], held[1])
        self.assertEqual(held[1], held[2])
        self.assertFalse(held[0].grants)
        self.assertIn(9, held[0].after.now)
        with self.assertRaises(TypeError):
            plans[13, ()] = ()

    def test_wrong_slot_order_template_and_type_rejected(self):
        for used, holes in ((13.0, (5,)), (13, (5.0,)), (14, (7, 5)), (15, (5, 5)),
                            (13, (18,)), (13, (19,)), (13, (5, 6)), (14, (19,)), (15, [5])):
            with self.assertRaises(ValueError):
                cap._seed(used, holes)
        rows = cap._expand()
        rows[-1][2][0]["inserted"].reverse()
        with self.assertRaisesRegex(ValueError, "observations"):
            cap._bind(rows)

    def test_read_only_lookup_retains_input_origin(self):
        a = cap.inspect_case(14, (5,))
        b = cap.inspect_case(15, (5, 19))
        self.assertEqual(a["contacts"], b["contacts"])
        self.assertNotEqual(a["source"], b["source"])
        self.assertEqual(a["contacts"][-1]["active"], (9,))
        self.assertFalse(a["contacts"][-1]["changed"])
        c = cap.inspect_case(15, (5, 12, 19))
        self.assertEqual(c["contacts"][-1]["inserted"], ((19, 1357),))
        self.assertEqual(c["contacts"][-1]["active"], ())
        self.assertFalse(c["player_write"] or c["earned_space"])
        with self.assertRaises(ValueError):
            cap.inspect_case(15, (5, 12, 19.0))
