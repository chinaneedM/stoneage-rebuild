from unittest import TestCase

from tools.stoneage_map_world_conditional_components import closure, downstream, portal_steps


class HeldComponentTests(TestCase):
    def test_terminals_cannot_be_used_to_reenter(self):
        distances = {(1, 0): 0, (0, 0): 1, (2, 0): 1}
        hits = portal_steps((1, 0), distances, set(distances), lambda a, b: True, ((1, 0), (-1, 0)))
        self.assertEqual(hits, {(0, 0): 1, (2, 0): 1})

    def test_landing_requires_directed_reentry(self):
        start, side = (0, 0), (1, 0)
        distances = {start: 0, side: 1}
        def check(allowed):
            return portal_steps(start, distances, {start}, allowed, ((1, 0),))
        self.assertEqual(check(lambda a, b: b == side), {})
        self.assertEqual(check(lambda a, b: b == start), {start: 2})

    def test_same_floor_relocation_keeps_the_new_landing(self):
        a, b, c = (1, 0, 1), (1, 1, 2), (2, 0, 0)
        data = {a: [((1, 1), b, 1)], b: [((1, 2), a, 2), ((0, 0), c, 3)], c: []}
        result = downstream(a, data.__getitem__, {1, 2, 3})
        self.assertEqual(result["distinct_landings_including_anchor"], 3)
        self.assertEqual(result["missing"], [3])
        self.assertEqual(result["witnesses"], [dict(floor=2, transfers=2, steps=4,
                                                    last_source=[1, 0, 0], landing=list(c))])

    def test_external_exit_cannot_bridge_two_parts(self):
        a, b = (1, 0, 0), (2, 1, 1)
        self.assertEqual(closure(a, {a: [((1, 0), b, 1)]}.__getitem__, {1, 3}), {a: ()})

    def test_no_zero_step_transfer(self):
        with self.assertRaises(ValueError):
            closure((1, 0, 0), lambda p: [((0, 0), (2, 0, 0), 0)], {1, 2})
