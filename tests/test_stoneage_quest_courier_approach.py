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

    def test_eight_door_cells_save_reload_and_clear_and_do_not_overwrite_prior_stops(self):
        from tests.test_stoneage_quest_courier_parcel_walk import TestWorld
        from tools.stoneage_quest_request_courier_roundtrip import bind_fixture
        from tools.stoneage_quest_courier_journal import entrance_notice
        from dataclasses import replace
        workspace = TemporaryDirectory()
        with workspace as folder:
            world = TestWorld(Path(folder))
            world.pack = bind_fixture()
            stops = ((63, 116), (102, 81), (104, 66), (56, 94))
            for i, (x, y) in enumerate(stops, 1):
                state = replace(world.new_game(i), player_position=MapPosition(i*1000, x, y))
                world.save_game(f"courier-approach-{i}-outside", state)
                self.assertFalse(entrance_notice(world.pack, state))
            previous = dict(world.saves)
            result = approach.verify_door_steps(world, workspace, world.pack)
            self.assertEqual((result["entry_cells"], result["timed_entries"]), (8, 0))
            self.assertEqual((len(world.moves), len(world.saves)), (16, 12))
            for key, value in previous.items():
                self.assertEqual(world.continue_game(key), value)
            with self.assertRaisesRegex(ValueError, "existing diagnostic slot"):
                approach.verify_door_steps(world, workspace, world.pack)
            with patch.dict(world.pack.quest_references, {}, clear=True):
                for value in world.saves.values():
                    self.assertFalse(entrance_notice(world.pack, value))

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
