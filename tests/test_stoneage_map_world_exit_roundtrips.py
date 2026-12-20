from collections import namedtuple
from types import SimpleNamespace
from unittest import TestCase

from tools.stoneage_map_world_exit_roundtrips import partition, reenter

Point = namedtuple("Point", "floor_id x y")
Edge = namedtuple("Edge", "source destination active time_token", defaults=(True, None))


def step(position, moved, warp):
    return SimpleNamespace(session=SimpleNamespace(player_position=position),
                           resolution=SimpleNamespace(moved=moved, warp_triggered=warp))


class HubReplayTests(TestCase):
    def setUp(self):
        self.a, self.b = Point(1, 4, 2), Point(2, 3, 3)
        self.other, self.side = Point(1, 4, 3), Point(2, 3, 4)
        self.start = SimpleNamespace(player_position=self.b)
        self.back = Edge(self.b, self.a)

    def test_source_cells_not_floor_pairs(self):
        entries = [Edge(self.a, self.b), Edge(self.other, self.b), self.back,
                   Edge(self.side, self.a, False), Edge(self.side, self.a, True, 0)]
        forward, reverse = partition(entries, 1, {2})
        self.assertEqual([e.source for e in forward], [self.a, self.other])
        self.assertEqual(reverse, [self.back])

    def test_conflicting_active_source_fails_closed(self):
        with self.assertRaises(ValueError):
            partition([self.back, Edge(self.b, self.other)], 1, {2})

    def test_depart_then_reenter(self):
        calls = []
        def move(start, destination):
            calls.append((start.player_position, destination))
            return step(self.side, True, False) if len(calls) == 1 else step(self.a, True, True)
        end, moves, status = reenter(SimpleNamespace(move_one_cell=move), self.start, self.back, [self.side])
        self.assertEqual((end.player_position, moves, status), (self.a, (self.side, self.b), "REACHED"))
        self.assertEqual(calls, [(self.b, self.side), (self.side, self.b)])

    def test_reject_bad_return_or_premature_trigger(self):
        for first, second in [(step(self.side, True, False), step(self.other, True, True)),
                              (step(self.side, True, False), step(self.a, True, False)),
                              (step(self.side, True, True), step(self.a, True, True))]:
            trace = iter((first, second))
            with self.assertRaises(ValueError):
                reenter(SimpleNamespace(move_one_cell=lambda *a, **k: next(trace)),
                        self.start, self.back, [self.side])

    def test_no_reentry_is_not_a_verified_return(self):
        blocked = SimpleNamespace(move_one_cell=lambda *a, **k: step(self.b, False, False))
        self.assertEqual(reenter(blocked, self.start, self.back, [self.side]),
                         (None, (), "NO_TWO_STEP_REENTRY"))
