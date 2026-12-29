"""Public edges with synthetic passable or blocked terrain. No private map or save."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_station_access as station
from tools.stoneage_character_npc_live_visual import LiveVisualGate
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState, encode_local_runtime_session
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_recovered25_npc_initial_occupancy import Recovered25NpcInitialOccupancySeed
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import MapPosition, PersistentPlayerState, PlayerState
from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology, LegacyWarpEdge


def topology():
    base, _ = station.routes.access._classic()
    edges = tuple(LegacyWarpEdge(MapPosition(*e.source), MapPosition(*e.destination))
                  for e in base + station.routes.access._extension())
    floors = {p.floor_id for e in edges for p in (e.source, e.destination)}
    floors.update(range(900000, 900000+1067-len(floors)))
    return HistoricalWorldTopology({n: HistoricalMapDefinition(n, 4096, 4096) for n in floors}, edges)


class World:
    """Synthetic single-cell adapter. All candidates still use the real planners and walks."""
    def __init__(self, graph):
        self.registry = RuntimeDynamicOccupancyRegistry()
        self.coordinator = SimpleNamespace(topology=graph, occupancy_registry=self.registry,
                                           stack=SimpleNamespace(collision_router=object()))
        self.commands = []
        self.views = []

    def new_game(self, hometown):
        xy = ((15, 22), (20, 16), (21, 16), (14, 20))[hometown-1]
        return LocalRuntimeSessionState("fixture", "recovered25", hometown, MapPosition(hometown*1000+6, *xy),
            PersistentPlayerState(character=PlayerState(dict(level=1, gold=10_000_000, transmigrations=0))))

    def read_viewport(self, state, *, radius):
        self.views.append((state.player_position, radius))

    def move_one_cell(self, state, *, destination):
        p = state.player_position
        if p.floor_id != destination.floor_id or max(abs(p.x-destination.x), abs(p.y-destination.y)) != 1:
            raise AssertionError("non-adjacent move")
        self.commands.append(destination)
        edge = self.coordinator.topology.active_warp_at(destination)
        updated = replace(state, player_position=edge.destination if edge else destination)
        return SimpleNamespace(session=updated, resolution=SimpleNamespace(
            moved=True, warp_triggered=edge is not None, encounter_suppressed=True))


class StationAccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = topology()
        cls.physical, doc = station.routes.plan_routes(cls.graph)
        cls.gates = doc["excluded_gates"]

    def setUp(self):
        self.facade = World(self.graph)
        live = LiveVisualGate({}, lambda: self.facade.registry)
        self.pack = SimpleNamespace(live_gate=live, warps={}, source_present=live.allows)
        for i, gate in enumerate(self.gates):
            key = tuple(gate["key"])
            floor, x, y = gate["source"]
            live.additions[key] = self.facade.registry.register_character(
                object_id=f"public:{i}", position=MapPosition(floor, x, y), overable=False, provenance="fixture")
            row = dict(key=key, floor=floor, x=x, y=y, indexed=True, role="WarpMan",
                       graphic=(16056, 16201, 16206, 16205)[i])
            if gate["condition"] == "LV>0":
                dest = tuple(gate["landing"])
                row.update(level_route=dict(target=dest, operator=">", operand=0, maxlevel=160,
                                           allowed_level_count=160, source_kind="EXACT_BATCH_NEGATIVE_FREE_REFERENCE"),
                           sections=[dict(conditions=("LV",), source_has_money=True,
                                          targets=[(dest, "COORDINATE_IN_BOUNDS_ONLY")])])
            self.pack.warps[key] = row
        allowed = SimpleNamespace(decision=CollisionDecision(True, "synthetic"))
        for owner in ("stoneage_quest_courier_cross_walk", "stoneage_quest_courier_approach",
                      "stoneage_runtime_dynamic_occupancy"):
            self.enterContext(patch(f"tools.{owner}.resolve_runtime_collision_with_occupancy",
                                    new=lambda **kwargs: allowed))

    def approach(self, gate, hometown):
        return station.approach_gate(self.facade, self.pack, self.physical, gate, hometown)

    def cross(self, gate, at):
        return station.cross_level(self.facade, self.pack, gate, at, {tuple(gate["key"])})

    def test_eight_walks_and_only_four_level_confirmations(self):
        successes = 0
        for gate in self.gates:
            for n, route in enumerate(gate["approaches"], 1):
                self.facade.commands.clear()
                self.facade.views.clear()
                if route["leg_targets"] is None:
                    with self.assertRaisesRegex(ValueError, "no screened"):
                        self.approach(gate, n)
                    self.assertFalse(self.facade.commands)
                    continue
                at, lengths = self.approach(gate, n)
                self.assertEqual(len(lengths), len(route["leg_targets"])+1)
                self.assertEqual(sum(lengths), len(self.facade.commands))
                center = MapPosition(*gate["source"])
                self.assertTrue(station._cardinal(at.player_position, center))
                self.assertNotIn(center, self.facade.commands)
                self.assertEqual(at.player_state, self.facade.new_game(n).player_state)
                before = encode_local_runtime_session(at)
                with patch.object(station, "dispatch_level", wraps=station.dispatch_level) as dispatch:
                    if gate["condition"] != "LV>0":
                        with self.assertRaisesRegex(ValueError, "item gate"):
                            self.cross(gate, at)
                        dispatch.assert_not_called()
                    else:
                        after = self.cross(gate, at)
                        self.assertEqual([call.kwargs["confirmed"] for call in dispatch.call_args_list], [False, True])
                        self.assertEqual(after.player_position, MapPosition(*gate["landing"]))
                        self.assertEqual(self.facade.views, [(at.player_position, 1), (after.player_position, 1)])
                        successes += 1
                self.assertEqual(encode_local_runtime_session(at), before)
        self.assertEqual(successes, 4)

    def test_final_approach_excludes_diagonals_and_all_warp_sources(self):
        gate = self.gates[0]
        with patch.object(station, "outdoor_path", wraps=station.outdoor_path) as search:
            self.approach(gate, 1)
        _, _, center, blocked = search.call_args.args
        self.assertIn(center, blocked)
        for dx in (-1, 1):
            for dy in (-1, 1):
                self.assertIn(MapPosition(center.floor_id, center.x+dx, center.y+dy), blocked)
        self.assertTrue(all(MapPosition(*r["source"]) in blocked for r in self.physical
                            if r["source"][0] == center.floor_id))
        self.assertFalse(station._cardinal(MapPosition(center.floor_id, center.x+1, center.y+1), center))

    def test_changed_gate_approach_or_physical_index_stops_before_movement(self):
        gate = deepcopy(self.gates[0])
        gate["approaches"][0]["leg_targets"].pop()
        for wrong in (gate, dict(self.gates[0], landing=[10601, 28, 48]), dict(self.gates[2], condition="LV>0")):
            with self.assertRaises(ValueError):
                self.approach(wrong, 1)
        with self.assertRaises(ValueError):
            self.approach(self.gates[0], True)
        with self.assertRaises(ValueError):
            station.approach_gate(self.facade, self.pack, self.physical[:-1], self.gates[0], 1)
        self.assertFalse(self.facade.commands)

    def test_mine_departure_checks_exact_gate_even_if_another_exit_reaches_the_same_floor(self):
        from tools.stoneage_quest_station_directions import for_site
        from tools.stoneage_quest_ticket_directions import gates as ticket_gates
        gate = self.gates[0]
        mine = for_site((10605, 42, 32), 2)

        def approach():
            return station.approach_gate(self.facade, self.pack, self.physical, gate, 2,
                                         expected_gates=mine.approach)

        for changed in (False, True):
            steps = list(mine.approach)
            if changed:
                steps[1] = ticket_gates(2, crossing=True)[1]

            def simulated(facade, state, target, physical):
                source, landing = steps.pop(0)
                return replace(state, player_position=MapPosition(*landing)), (MapPosition(*source),)

            with patch.object(station, "leg", side_effect=simulated):
                if changed:
                    with self.assertRaisesRegex(ValueError, "directed station gate"):
                        approach()
                else:
                    at, _ = approach()
                    self.assertTrue(station._cardinal(at.player_position, MapPosition(*mine.level[0])))

    def test_invisible_stale_or_changed_level_binding_does_not_dispatch(self):
        gate = self.gates[1]
        key = tuple(gate["key"])
        at, _ = self.approach(gate, 3)
        row = self.pack.warps[key]
        with patch.object(station, "dispatch_level", side_effect=AssertionError):
            with self.assertRaises(ValueError):
                station.cross_level(self.facade, self.pack, gate, at, set())
            for k, value in (("target", (20711, 4, 4)), ("operand", False), ("maxlevel", 160.0),
                             ("operator", ">="), ("source_kind", "other")):
                with patch.dict(row["level_route"], {k: value}), self.assertRaises(ValueError):
                    self.cross(gate, at)
            for k, value in (("graphic", 0), ("indexed", 1), ("sections", []), ("paid_return_site", True)):
                with patch.dict(row, {k: value}), self.assertRaises(ValueError):
                    self.cross(gate, at)
            self.facade.registry.remove(self.pack.live_gate.additions[key].object_id)
            with self.assertRaises(ValueError):
                self.cross(gate, at)

    def test_seeded_gate_with_ground_item_keeps_unique_character(self):
        gate = self.gates[0]
        key = tuple(gate["key"])
        live, registry = self.pack.live_gate, self.facade.registry
        original = registry.remove(live.additions.pop(key).object_id)
        seed = Recovered25NpcInitialOccupancySeed(1, "WarpMan", original.position, False, "fixture", True, "fixture")
        live.seeds[key] = seed
        registry.register_character(object_id=seed.object_id, position=seed.position,
                                    overable=seed.overable, provenance=seed.provenance)
        registry.register_item(object_id="item", position=seed.position, overable=True, provenance="fixture")
        at, _ = self.approach(gate, 1)
        self.assertEqual(self.cross(gate, at).player_position, MapPosition(*gate["landing"]))

    def test_wrong_registry_ambiguous_or_displaced_source_cannot_dispatch(self):
        gate = self.gates[0]
        at, _ = self.approach(gate, 1)
        key = tuple(gate["key"])
        live, registry = self.pack.live_gate, self.facade.registry
        original = live.additions[key]
        with patch.object(station, "dispatch_level", side_effect=AssertionError):
            for owner, field, value in (
                    (self.facade.coordinator, "occupancy_registry", RuntimeDynamicOccupancyRegistry()),
                    (live, "seeds", {key: original}),
                    (live, "shared_appearances", {key: (original.position, (original,))})):
                with self.subTest(field=field), patch.object(owner, field, value):
                    self.assertTrue(self.pack.source_present(key))
                    with self.assertRaises(ValueError):
                        self.cross(gate, at)
            registry.register_character(object_id="other", position=original.position,
                                        overable=True, provenance="fixture")
            self.assertTrue(self.pack.source_present(key))
            with self.assertRaises(ValueError):
                self.cross(gate, at)
            registry.remove("other")
            registry.remove(original.object_id)
            live.additions[key] = registry.register_item(object_id="wrong-kind", position=original.position,
                                                         overable=False, provenance="fixture")
            self.assertTrue(self.pack.source_present(key))
            with self.assertRaises(ValueError):
                self.cross(gate, at)
            live.additions[key] = registry.register_character(
                object_id="moved", position=MapPosition(100, 100, 100), overable=False, provenance="fixture")
            self.assertTrue(self.pack.source_present(key))
            with self.assertRaises(ValueError):
                self.cross(gate, at)
            with self.assertRaises(ValueError):
                self.approach(gate, 1)

    def test_cannot_rebind_actor_or_registry_between_cancel_and_confirm(self):
        gate = self.gates[0]
        at, _ = self.approach(gate, 1)
        key = tuple(gate["key"])
        actor = self.pack.live_gate.additions[key]
        original = self.facade.registry
        for replace_registry in (False, True):
            self.facade.registry = self.facade.coordinator.occupancy_registry = original
            original.upsert(actor)

            def rebind(facade, session, row, *, confirmed):
                self.assertFalse(confirmed)
                if replace_registry:
                    facade.registry = facade.coordinator.occupancy_registry = RuntimeDynamicOccupancyRegistry()
                    facade.registry.upsert(actor)
                else:
                    facade.registry.upsert(replace(actor))
                self.assertTrue(self.pack.source_present(key))
                return session, "CANCELLED"

            with self.subTest(registry=replace_registry):
                with patch.object(station, "dispatch_level", side_effect=rebind) as dispatch:
                    with self.assertRaisesRegex(ValueError, "rebound"):
                        self.cross(gate, at)
                    dispatch.assert_called_once()

    def test_must_recheck_live_identity_between_cancel_and_confirm(self):
        gate = self.gates[1]
        at, _ = self.approach(gate, 4)
        key = tuple(gate["key"])
        def remove(facade, session, row, *, confirmed):
            self.assertFalse(confirmed)
            self.facade.registry.remove(self.pack.live_gate.additions[key].object_id)
            return session, "CANCELLED"
        with patch.object(station, "dispatch_level", side_effect=remove) as dispatch, self.assertRaises(ValueError):
            self.cross(gate, at)
        dispatch.assert_called_once()

    def test_exit_frontiers_are_observations_not_hardcoded_outcomes(self):
        gate = self.gates[1]
        at, _ = self.approach(gate, 3)
        with self.assertRaises(ValueError):
            station.screened_exit(self.facade, at)
        landed = self.cross(gate, at)
        blocked = SimpleNamespace(decision=CollisionDecision(False, "synthetic"))
        self.facade.commands.clear()
        with patch("tools.stoneage_runtime_dynamic_occupancy.resolve_runtime_collision_with_occupancy",
                   new=lambda **kwargs: blocked):
            result = station.screened_exit(self.facade, landed)
        self.assertEqual([r["status"] for r in result], ["DIRECTED_FRONTIER_EXHAUSTED"]*4)
        self.assertFalse(self.facade.commands)
        result = station.screened_exit(self.facade, landed)
        self.assertEqual([r["status"] for r in result], ["REACHED"]*4)
        self.assertEqual([r["arrival"] for r in result], [[20712, 21, 27]]+[[20711, 17, 5]]*3)
        self.assertEqual(sum(r["steps"] for r in result), len(self.facade.commands))
