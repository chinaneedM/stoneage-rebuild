"""Synthetic maps, occupancy, sessions and saves. No NPC pack or private map files."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from tools import stoneage_quest_courier_room_walk as rooms
from tools.stoneage_local_runtime_core import (
    LocalRuntimeSessionState, decode_local_runtime_session, encode_local_runtime_session,
)
from tools.stoneage_map_collision_model import CHARACTER, DynamicOccupant
from tools.stoneage_singleplayer_domain import MapPosition, PersistentPlayerState, PlayerState
from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology, LegacyWarpEdge


# Independent fixtures: landing, second exit, exterior, issuer site, recipient site.
ROOMS = (
    ((10, 15), (10, 16), (63, 117), (14, 17), (14, 20)),
    ((15, 21), (16, 21), (103, 80), (15, 16), (16, 16)),
    ((15, 21), (16, 21), (105, 66), (14, 16), (16, 16)),
    ((15, 21), (16, 21), (55, 93), (17, 19), (19, 16)),
)


class FixtureFacade:
    def __init__(self, folder):
        maps = {i: HistoricalMapDefinition(i, 1, 1) for i in range(5000, 6055)}
        edges = []
        for i, (landing, other, exterior, _, _) in enumerate(ROOMS, 1):
            for floor in (1000*i, 1000*i+6, 1000*i+11):
                maps[floor] = HistoricalMapDefinition(floor, 120, 120)
            edges.extend(LegacyWarpEdge(MapPosition(i*1000+11, *cell), MapPosition(i*1000, *exterior))
                         for cell in (landing, other))
        self.store = rooms.LocalFilesystemPersistenceStore(folder)
        router = SimpleNamespace(routed_step_verdict=lambda **_: SimpleNamespace(
            decision=rooms.CollisionDecision(True)))
        self.coordinator = SimpleNamespace(
            topology=HistoricalWorldTopology(maps, tuple(edges)), persistence=self.store,
            stack=SimpleNamespace(collision_router=router),
            occupancy_registry=SimpleNamespace(query=lambda _: SimpleNamespace(occupants=())))
        self.saves = {}
        self.loads = []
        self.moves = []

    def new_game(self, i):
        player = PersistentPlayerState(character=PlayerState(dict(gold=10_000_000, level=1)))
        return LocalRuntimeSessionState("fixture", "synthetic", i, MapPosition(i*1000+6, 1, 2),
                                        player, frozenset({"unchanged"}))

    def save_revision(self, key):
        raw = self.store.load(key)
        return None if raw is None else sha256(raw.encode()).hexdigest()

    def save_game(self, key, session):
        self.store.save(key, encode_local_runtime_session(session))
        self.saves[key] = session

    def continue_game(self, key):
        self.loads.append(key)
        return decode_local_runtime_session(self.store.load(key))

    def read_viewport(self, session, radius):
        return session.player_position, radius

    def move_one_cell(self, session, destination):
        self.moves.append((session.player_position, destination))
        edge = self.coordinator.topology.active_warp_at(destination)
        moved = replace(session, player_position=edge.destination if edge else destination)
        resolution = SimpleNamespace(moved=True, warp_triggered=bool(edge), encounter_suppressed=bool(edge))
        return SimpleNamespace(session=moved, resolution=resolution)


class RoomTests(unittest.TestCase):
    def setUp(self):
        self.workspace = TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.facade = FixtureFacade(Path(self.workspace.name))
        self.coordinator = self.facade.coordinator

    def test_four_fixtures_eight_distinct_walks_and_exact_return_with_reload_and_replay(self):
        result = rooms.verify_rooms(self.facade, self.workspace)
        rows = result.pop("rows")
        self.assertEqual(result, dict(position_substitutions=4, timed_entries=0,
                                      npc_presence_verified=False, npc_interactions=0, full_routes=0))
        self.assertEqual((len(rows), len(self.facade.saves), len(self.facade.loads)), (8, 20, 32))
        offset = 0
        for n, row in enumerate(rows):
            i, role = n // 2 + 1, ("issuer", "recipient")[n % 2]
            floor = i*1000+11
            landing, other, exterior, issuer, recipient = ROOMS[i-1]
            self.assertEqual((row["hometown"], row["role"]), (i, role))
            self.assertEqual((row["placement"], row["exit_placement"]),
                             ((4071, 4072), (4193, 4194), (4267, 4268), (4306, 4307))[i-1])
            self.assertEqual(row["landing"], [floor, *landing])
            self.assertEqual(row["site"], [floor, *(issuer if role == "issuer" else recipient)])
            self.assertEqual(row["exterior"], [i*1000, *exterior])
            self.assertEqual((row["radius"], row["save_reloads"], row["replayed"]), (1, 4, True))
            length = row["approach_steps"] + row["return_steps"]
            steps = self.facade.moves[offset:offset+length]
            self.assertEqual(steps, self.facade.moves[offset+length:offset+2*length])
            offset += length*2
            origin = MapPosition(floor, *landing)
            self.assertEqual((steps[0][0], steps[-1][1]), (origin, origin))
            self.assertTrue(all(rooms.near(p, q) for p, q in steps))
            forbidden = {MapPosition(floor, *xy) for xy in (issuer, recipient, other, landing)}
            self.assertFalse(forbidden.intersection(q for p, q in steps[:-1]))
            stop = steps[row["approach_steps"]-1][1]
            self.assertTrue(rooms.near(stop, MapPosition(*row["site"])))
            self.assertEqual(rooms.point(stop), row["stop"])
        self.assertEqual(offset, len(self.facade.moves))

    def test_plan_only_no_state_mutation_and_return_respects_directed_collision(self):
        landing, site, exterior, approach, back = rooms.plan_room(self.coordinator, 2, "issuer")
        self.assertEqual((landing, site, exterior), (MapPosition(2011, 15, 21), MapPosition(2011, 15, 16),
                                                      MapPosition(2000, 103, 80)))
        self.assertTrue(rooms.near(approach[-1], site))
        self.assertEqual(back[-1], landing)
        def one_way(origin, destination):
            return SimpleNamespace(decision=rooms.CollisionDecision(destination != landing, "one way"))
        self.coordinator.stack.collision_router.routed_step_verdict = one_way
        with self.assertRaisesRegex(ValueError, "not witnessed"):
            rooms.plan_room(self.coordinator, 2, "issuer")
        self.assertFalse(self.facade.saves or self.facade.moves or self.facade.loads)

    def test_occupied_neighbors_cannot_be_replaced_by_a_more_distant_stop(self):
        site = MapPosition(1011, 14, 17)
        blocker = DynamicOccupant(CHARACTER, overable=False)
        self.coordinator.occupancy_registry.query = lambda q: SimpleNamespace(
            occupants=(blocker,) if rooms.near(q, site) else ())
        with self.assertRaisesRegex(ValueError, "not witnessed"):
            rooms.verify_rooms(self.facade, self.workspace)
        self.assertFalse(self.facade.moves)

    def test_rejects_both_bodies_jump_early_reentry_and_equivalent_exit(self):
        graph = self.coordinator.topology
        def p(x, y):
            return MapPosition(1011, x, y)
        origin, other, site, recipient = p(10, 15), p(10, 16), p(14, 17), p(14, 20)
        def check(path, back):
            rooms.checked_room_paths(graph, origin, site, {site, recipient, other}, path, back)
        approach = (p(11, 16), p(12, 17), p(13, 17))
        back = (p(12, 17), p(11, 16), origin)
        check(approach, back)
        for path, ret in ((approach[1:], back), (approach, (origin,)), (approach, (*back[:-1], other)),
                          ((approach[0], origin, *approach), back), ((*approach, site, approach[-1]), back),
                          (approach, (p(13, 18), p(13, 19), recipient, p(13, 19), p(13, 18), *back))):
            with self.subTest(path=path, back=ret), self.assertRaises(ValueError):
                check(path, ret)

    def test_wrong_missing_timed_or_activated_exterior_rejected_before_any_save(self):
        graph = self.coordinator.topology
        edge, *others = graph.legacy_warps
        for first in ((replace(edge, active=False),), (replace(edge, time_token="M"),),
                      (replace(edge, destination=MapPosition(1000, 63, 118)),),
                      (edge, LegacyWarpEdge(edge.destination, edge.source))):
            self.coordinator.topology = replace(graph, legacy_warps=(*first, *others))
            with self.subTest(first=first), self.assertRaisesRegex(ValueError, "reverse exit"):
                rooms.verify_rooms(self.facade, self.workspace)
        self.assertFalse(self.facade.moves or self.facade.saves)

    def test_only_matching_disposable_store_and_unused_slots(self):
        other = TemporaryDirectory()
        self.addCleanup(other.cleanup)
        for invalid in (other, Path(self.workspace.name), SimpleNamespace(name=self.workspace.name)):
            with self.assertRaisesRegex(ValueError, "temporary"):
                rooms.verify_rooms(self.facade, invalid)
        self.facade.store.save("courier-room-1-origin", "unchanged")
        with self.assertRaisesRegex(ValueError, "existing room slot"):
            rooms.verify_rooms(self.facade, self.workspace)
        self.assertEqual(self.facade.store.load("courier-room-1-origin"), "unchanged")
        self.assertFalse(self.facade.moves or self.facade.saves)

    def test_changed_midpoint_checkpoint_is_never_used_for_return(self):
        original = self.facade.continue_game
        def corrupt(key):
            state = original(key)
            return replace(state, world_flags=frozenset()) if key.endswith("-near") else state
        self.facade.continue_game = corrupt
        with self.assertRaisesRegex(ValueError, "room checkpoint drift"):
            rooms.verify_rooms(self.facade, self.workspace)
        self.assertEqual(self.facade.loads[-1], "courier-room-1-issuer-near")
        self.assertFalse(any(self.coordinator.topology.active_warp_at(q) for p, q in self.facade.moves))

    def test_canonical_move_that_advances_progress_invalidates_the_walk(self):
        original = self.facade.move_one_cell
        def advance(session, destination):
            result = original(session, destination)
            result.session = replace(result.session, world_flags=frozenset({"unexpected"}))
            return result
        self.facade.move_one_cell = advance
        with self.assertRaisesRegex(ValueError, "canonical replay drift"):
            rooms.verify_rooms(self.facade, self.workspace)
        self.assertEqual(list(self.facade.saves), ["courier-room-1-origin"])
