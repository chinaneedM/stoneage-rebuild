from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_courier_approach as approach
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology, LegacyWarpEdge


def p(x, y):
    return MapPosition(1000, x, y)


class ExteriorTests(unittest.TestCase):
    def setUp(self):
        self.start = p(1, 2)
        self.gate = p(5, 2)
        self.other = p(4, 2)
        self.forbidden = {self.start, self.gate, self.other}
        self.graph = HistoricalWorldTopology(
            maps={1000: HistoricalMapDefinition(1000, 8, 6)},
            legacy_warps=(LegacyWarpEdge(self.start, p(0, 0)),
                          LegacyWarpEdge(p(2, 2), p(7, 5))))
        self.coordinator = SimpleNamespace(
            topology=self.graph, stack=SimpleNamespace(collision_router=object()),
            occupancy_registry=SimpleNamespace(query=lambda _: SimpleNamespace(occupants=())))
        self.facade = SimpleNamespace(coordinator=self.coordinator)

    def test_all_eight_timed_cells_excluded_even_if_absent_from_active_topology(self):
        rows = list(approach.placements())
        self.assertEqual(len(rows), 4)
        for ordinal, out, gate, other, forbidden in rows:
            self.assertEqual(out["source"][0], ordinal*1000+6)
            self.assertEqual(gate["target"][0], ordinal*1000+11)
            self.assertEqual(other["target"][0], ordinal*1000+14)
            for cell in (gate["source"], other["source"], out["target"]):
                self.assertIn(MapPosition(*cell), forbidden)
        for target in ((2000, 102, 80), (4000, 56, 93)):
            self.assertIn(MapPosition(*target), rows[target[0]//1000-1][-1])

    def test_departing_return_portal_is_allowed_but_reentry_and_hidden_doors_are_not(self):
        calls = []
        def collision(**args):
            q = args["destination"]
            calls.append(q)
            return SimpleNamespace(decision=approach.CollisionDecision(True, "fixture"))
        with patch.object(approach, "resolve_runtime_collision_with_occupancy", side_effect=collision):
            end, path = approach.outdoor_path(self.facade, self.start, self.gate, self.forbidden)
        self.assertTrue(approach.near(end, self.gate))
        self.assertFalse(self.forbidden.intersection(calls))
        self.assertFalse((self.forbidden | {p(2, 2)}).intersection(path))
        self.assertEqual(end, path[-1])

    def test_rejects_jumps_wrong_floors_portals_and_stopping_short(self):
        safe = (p(2, 1), p(3, 1), p(4, 1))
        check = lambda path: approach.checked_path(self.graph, self.start, self.gate, self.forbidden, path)
        self.assertEqual(check(safe), p(4, 1))
        for route in ((), safe[:-1], safe[1:], (MapPosition(1011, 2, 1),),
                      (p(2, 2), *safe[1:]), (safe[0], self.start, *safe),
                      (*safe, self.gate), (*safe[:-1], self.other)):
            with self.subTest(route=route), self.assertRaises(ValueError):
                check(route)

    def test_no_fallback_to_distant_cell_or_changed_position(self):
        denied = SimpleNamespace(decision=approach.CollisionDecision(False, "fixture"))
        with patch.object(approach, "resolve_runtime_collision_with_occupancy", return_value=denied):
            with self.assertRaisesRegex(ValueError, "not witnessed"):
                approach.outdoor_path(self.facade, self.start, self.gate, self.forbidden)

    def test_only_a_matching_disposable_directory_may_receive_test_saves(self):
        with TemporaryDirectory() as tmp, TemporaryDirectory() as other:
            self.coordinator.persistence = approach.LocalFilesystemPersistenceStore(Path(tmp))
            for obj in (Path(tmp), SimpleNamespace(name=tmp)):
                with self.assertRaisesRegex(ValueError, "temporary"):
                    approach.verify(self.facade, obj, None)
            nested = TemporaryDirectory(dir=other)
            with nested:
                with self.assertRaisesRegex(ValueError, "temporary"):
                    approach.verify(self.facade, nested, None)
            self.assertFalse(list(Path(tmp).iterdir()))
