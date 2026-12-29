"""Synthetic two-floor controls. Actual paths are checked only by source CI."""
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tools import stoneage_quest_courier_cross_walk as cross
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology, LegacyWarpEdge


@dataclass(frozen=True)
class Actor:
    player_position: MapPosition
    player_state: tuple = ("unchanged",)
    world_flags: frozenset = frozenset()


def pos(x, y):
    return MapPosition(1000, x, y)


def row(src, dst, timed=False):
    return dict(source=cross.point(src), target=cross.point(dst), timed=timed)


class CrossingTests(TestCase):
    def setUp(self):
        self.start = Actor(pos(0, 2))
        self.gate = pos(4, 2)
        self.dest = MapPosition(100, 0, 0)
        self.dormant = pos(1, 2)
        self.other = pos(3, 2)
        self.edge = LegacyWarpEdge(self.gate, self.dest)
        self.graph = HistoricalWorldTopology(
            maps={1000: HistoricalMapDefinition(1000, 8, 8),
                  100: HistoricalMapDefinition(100, 8, 8)},
            legacy_warps=(self.edge, LegacyWarpEdge(self.other, pos(0, 1))))
        self.rows = [row(self.gate, self.dest), row(self.dormant, pos(7, 7), True)]
        self.moved = []
        c = SimpleNamespace(topology=self.graph, stack=SimpleNamespace(collision_router=object()),
                            occupancy_registry=SimpleNamespace(query=lambda p: SimpleNamespace(occupants=())))
        def move(state, destination):
            self.moved.append(destination)
            edge = self.graph.active_warp_at(destination)
            arrived = edge.destination if edge else destination
            return SimpleNamespace(session=replace(state, player_position=arrived),
                                   resolution=SimpleNamespace(moved=True, warp_triggered=bool(edge),
                                                               encounter_suppressed=bool(edge)))
        self.facade = SimpleNamespace(coordinator=c, move_one_cell=move)

    def test_links_use_first_stage_items_in_both_directions(self):
        self.assertEqual(cross.links(), {1: 2, 2: 1, 3: 4, 4: 3})
        with patch.object(cross, "_recipient", return_value=None), self.assertRaises(ValueError):
            cross.links()

    def test_ordinary_portal_is_the_last_step_and_hidden_entrances_are_excluded(self):
        allowed = SimpleNamespace(decision=cross.CollisionDecision(True))
        with patch.object(cross, "resolve_runtime_collision_with_occupancy", return_value=allowed):
            arrived, commands = cross.leg(self.facade, self.start, 100, self.rows)
        self.assertEqual(arrived, Actor(self.dest))
        self.assertEqual(tuple(self.moved), commands)
        self.assertEqual(commands[-1], self.gate)
        self.assertFalse({self.other, self.dormant}.intersection(commands))

    def test_no_implicit_warp_or_timed_entry_or_timed_landing(self):
        for wrong in ([], [row(self.gate, self.dest, True)], [row(self.gate, MapPosition(100, 1, 1))],
                      self.rows + [row(self.dest, self.gate, True)],
                      self.rows + [row(self.start.player_position, self.gate, True)]):
            with self.subTest(rows=wrong), self.assertRaises(ValueError):
                cross.leg(self.facade, self.start, 100, wrong)
        self.assertFalse(self.moved)

    def test_rejects_path_jump_and_unqualified_intermediate_entries_before_replay(self):
        for path in ((self.gate,), (self.dormant, pos(2, 2), pos(3, 3), self.gate),
                     (pos(1, 1), pos(2, 1), self.other, self.gate)):
            with patch.object(cross, "plan_directed_collision", return_value=(path, "PLANNED", {})), \
                    self.assertRaises(ValueError):
                cross.leg(self.facade, self.start, 100, self.rows)
        self.assertFalse(self.moved)

    def test_wrong_save_scope_is_rejected_before_reading(self):
        tmp = TemporaryDirectory()
        with tmp, TemporaryDirectory() as other:
            self.facade.coordinator.persistence = cross.LocalFilesystemPersistenceStore(Path(other))
            with self.assertRaisesRegex(ValueError, "disposable"):
                cross.cross(self.facade, tmp, {})
            self.assertFalse(list(Path(other).iterdir()))
