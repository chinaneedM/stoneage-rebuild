"""Pinned public crossings with synthetic terrain. No source assets, bus rides or saves."""
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tests.test_stoneage_quest_station_access import World, topology
from tools import stoneage_quest_regional_shop_walk as regional
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology, LegacyWarpEdge


def field(x, y):
    return MapPosition(300, x, y)


def terrain(allowed):
    return patch.object(regional, "collision",
                        new=lambda c, p, q: CollisionDecision(allowed(p, q), "synthetic"))


class RegionalShopWalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = topology()
        cls.physical, _ = regional.plan_routes(cls.graph)
        cls.births, cls.approach, cls.back, cls.blocked = regional.routes(cls.physical)

    def setUp(self):
        self.facade = World(self.graph)
        self.fresh = self.facade.new_game(3)

    def test_public_crossings_respect_direction_and_hidden_cells(self):
        record = json.loads(regional.pinned(regional.REPORT, regional.PIN))
        exclusions = {MapPosition(*p) for p in record["excluded_cells"]}
        portals = {MapPosition(*row["source"]) for row in self.physical}
        timed = {MapPosition(*row["source"]) for row in self.physical if row["timed"]}
        protected = exclusions | {regional.MERCHANT, regional.TARGET, regional.START, regional.END}
        self.assertEqual(len(exclusions), 14)
        self.assertEqual(len(timed), 14)
        self.assertTrue(protected | portals <= self.blocked)
        self.assertEqual(len(self.births), 4)
        for home, route in enumerate(self.births, 1):
            self.assertEqual(route[0][0].floor_id, home*1000+6)
            self.assertEqual([q.floor_id for _, q in route],
                             [home*1000, 100, 31401, 40] if home < 3 else [home*1000, 200, 31501, 40])
        self.assertEqual(len(self.approach), 30)
        self.assertEqual(self.approach[:2], (
            (MapPosition(31301, 10, 10), MapPosition(5000, 46, 18)),
            (MapPosition(5000, 57, 24), field(264, 418))))
        self.assertEqual(self.approach[23:25], (
            (MapPosition(30509, 10, 40), MapPosition(30510, 8, 32)),
            (MapPosition(30510, 46, 17), MapPosition(30509, 59, 26))))
        self.assertEqual(self.approach[-1], (field(388, 337), MapPosition(30504, 22, 19)))
        self.assertEqual(self.back, (self.approach[-1][::-1],))
        for route in (*self.births, self.approach, self.back):
            for source, target in route:
                edge = self.graph.active_warp_at(source)
                self.assertTrue(edge.active)
                self.assertIsNone(edge.time_token)
                self.assertEqual(edge.destination, target)
                self.assertFalse({source, target} & (timed | protected))

    def test_missing_or_timed_passage_and_cave_shortcut_fail_closed(self):
        gate, landing = self.approach[23]
        without = [r for r in self.physical if MapPosition(*r["source"]) != gate]
        with self.assertRaises(ValueError):
            regional.routes(without)
        for point in (gate, landing):
            index = [dict(r, timed=True) if MapPosition(*r["source"]) == point else r
                     for r in self.physical]
            with self.subTest(point=point), self.assertRaises(ValueError):
                regional.routes(index)
        # Both ends are on 30509. A check of floor numbers alone loses the cave.
        selected = regional.SELECT
        with patch.object(regional, "SELECT", selected[:23]+selected[25:]), self.assertRaises(ValueError):
            regional.routes(self.physical)

    def test_four_birth_routes_walk_the_selected_sources_only(self):
        for home, route in enumerate(self.births, 1):
            self.facade.commands.clear()
            fresh = self.facade.new_game(home)
            with self.subTest(home=home), terrain(lambda p, q: True):
                reached, sizes = regional._legs(self.facade, fresh, route, self.blocked)
                self.assertEqual(sum(sizes), len(self.facade.commands))
                self.assertEqual([p for p in self.facade.commands if p in self.blocked],
                                 [source for source, _ in route])
                self.assertEqual(reached, replace(fresh, player_position=route[-1][1]))

    def test_cave_sides_shop_and_return_are_walked(self):
        # Only the real detour through 30510 crosses this synthetic partition.
        def allowed(p, q):
            return p.floor_id != 30509 or (p.x < 30) == (q.x < 30)

        paid = replace(self.fresh, player_position=MapPosition(31301, 10, 104))
        raw = regional.encode(paid)
        with terrain(allowed):
            room, sizes = regional._legs(self.facade, paid, self.approach, self.blocked)
            self.assertEqual(room.player_position, self.back[0][0])
            self.assertEqual(len(sizes), 30)
            self.assertTrue(all(n > 0 for n in sizes))
            self.assertEqual(sum(sizes), len(self.facade.commands))
            self.assertEqual([q for q in self.facade.commands if q in self.blocked],
                             [p for p, _ in self.approach])
            self.facade.commands.clear()
            # Arriving on a return portal is not a step onto it.
            with self.assertRaises(ValueError):
                regional._legs(self.facade, room, self.back, self.blocked)
            self.assertFalse(self.facade.commands)
            shop, size = regional._stop(self.facade, room, regional.MERCHANT, self.blocked)
            self.assertEqual(len(self.facade.commands), size)
            self.assertFalse(self.blocked.intersection(self.facade.commands))
            p = shop.player_position
            self.assertEqual(abs(p.x-10)+abs(p.y-11), 1)
            returned, sizes = regional._legs(self.facade, shop, self.back, self.blocked)
            self.assertEqual(returned.player_position, field(388, 337))
            self.assertEqual(self.facade.commands[-1], self.back[0][0])
            self.assertEqual(size+sum(sizes), len(self.facade.commands))
            stop, n = regional._stop(self.facade, returned, regional.START, self.blocked)
            self.assertIn(stop.player_position, regional.neighbors(self.graph, regional.START, self.blocked))
            self.assertFalse(self.blocked.intersection(self.facade.commands[-n:]))
        self.assertEqual(regional.encode(paid), raw)
        self.assertEqual(replace(stop, player_position=paid.player_position), paid)

    def test_no_crossing_wrong_landing_or_non_walked_destination(self):
        gate, landing = self.back[0]
        before = replace(self.fresh, player_position=MapPosition(30504, 21, 19))
        for targets, expected in ((set(), None), ({before.player_position}, None),
                                  ({regional.MERCHANT}, None), ({gate}, None), ({landing}, None),
                                  ({gate}, field(388, 338)), ({MapPosition(30504, 5000, 0)}, None)):
            with self.subTest(targets=targets, expected=expected), self.assertRaises(ValueError):
                regional._travel(self.facade, before, targets, self.blocked, expected)
        with terrain(lambda p, q: False), self.assertRaises(ValueError):
            regional._travel(self.facade, before, {gate}, self.blocked, landing)
        self.assertFalse(self.facade.commands)

    def test_inactive_timed_or_reversed_edge_rejected_before_any_move(self):
        gate, landing = self.back[0]
        state = replace(self.fresh, player_position=MapPosition(30504, 21, 19))
        for edge in (LegacyWarpEdge(gate, landing, active=False),
                     LegacyWarpEdge(gate, landing, time_token="M"), LegacyWarpEdge(landing, gate)):
            graph = HistoricalWorldTopology({n: self.graph.maps[n] for n in (300, 30504)}, (edge,))
            facade = World(graph)
            with self.subTest(edge=edge), terrain(lambda p, q: True), self.assertRaises(ValueError):
                regional._travel(facade, state, {gate}, self.blocked, landing)
            self.assertFalse(facade.commands)

    def test_protected_objects_and_transport_endpoints_cannot_be_starts(self):
        for point in (regional.START, regional.END, regional.TARGET, regional.MERCHANT):
            origin = replace(self.fresh, player_position=point)
            side = replace(point, y=point.y-1)
            with self.subTest(point=point), terrain(lambda p, q: True), self.assertRaises(ValueError):
                regional._travel(self.facade, origin, {side}, self.blocked)
        self.assertFalse(self.facade.commands)

    def test_stop_requires_a_walk_to_an_open_cardinal_cell(self):
        blocked = self.blocked | regional.neighbors(self.graph, regional.START, self.blocked)
        before = replace(self.fresh, player_position=field(391, 340))
        with terrain(lambda p, q: True):
            with self.assertRaises(ValueError):
                regional._stop(self.facade, before, regional.START, blocked)
            self.assertFalse(self.facade.commands)
            after, size = regional._stop(self.facade, before, regional.START, self.blocked | {field(393, 340)})
        self.assertEqual(len(self.facade.commands), size)
        self.assertNotIn(field(393, 340), self.facade.commands)
        self.assertNotIn(regional.START, self.facade.commands)
        self.assertIn(after.player_position, {field(394, 339), field(394, 341), field(395, 340)})

    def test_invalid_planner_and_replay_results_are_rejected(self):
        origin, goal = field(392, 340), field(393, 340)
        state = replace(self.fresh, player_position=origin)
        for path in ((), (field(392, 339),), (regional.START, goal)):
            with patch.object(regional, "plan_directed_collision", return_value=(path, "PLANNED", {})), \
                    self.assertRaises(ValueError):
                regional._travel(self.facade, state, {goal}, self.blocked)
        self.assertFalse(self.facade.commands)
        for bad in (state, replace(state, player_position=goal, hometown_ordinal=1)):
            with terrain(lambda p, q: True), patch.object(regional, "walk", return_value=bad), \
                    self.assertRaises(ValueError):
                regional._travel(self.facade, state, {goal}, self.blocked)


class RegionalBoundaryTests(unittest.TestCase):
    def setUp(self):
        # Two ordinary sources share a landing on a reverse portal. A timed
        # and an inactive source both land beside the target and must not count.
        self.arrival = field(409, 296)
        self.observed = field(394, 339)
        self.far = field(407, 300)
        graph = HistoricalWorldTopology(
            {i: HistoricalMapDefinition(i, 500, 500) for i in (300, 5000)},
            (LegacyWarpEdge(MapPosition(5000, 1, 1), self.arrival),
             LegacyWarpEdge(MapPosition(5000, 1, 2), self.arrival),
             LegacyWarpEdge(self.arrival, MapPosition(5000, 1, 1)),
             LegacyWarpEdge(MapPosition(5000, 1, 3), self.far, time_token="M"),
             LegacyWarpEdge(MapPosition(5000, 1, 4), self.far, active=False)))
        self.facade = World(graph)
        self.blocked = {self.arrival, regional.START, regional.END, regional.TARGET}

    def measure(self, edges, extra=()):
        with terrain(lambda p, q: (p, q) in edges):
            result = regional.boundary(self.facade, self.observed, self.blocked | set(extra))
        self.assertFalse(self.facade.commands)
        return result

    def test_reverse_search_requires_forward_motion_and_a_real_landing_exit(self):
        side = (self.far, field(407, 299))
        diagonal = (self.arrival, field(408, 297))
        result = self.measure({side, diagonal})
        self.assertEqual(result, dict(goals=8, reverse_cells=9, ordinary_landings=1, matching_landings=1,
                                      from_observed_stop=False, near_neighbor_hits=0, far_neighbor_hits=1))
        reverse = self.measure({side[::-1], diagonal[::-1]})
        self.assertEqual(reverse["reverse_cells"], 8)
        self.assertEqual(reverse["matching_landings"], 0)
        self.assertEqual(reverse["far_neighbor_hits"], 0)
        blocked = self.measure({side, diagonal}, [diagonal[1]])
        self.assertEqual(blocked["goals"], 7)
        self.assertEqual(blocked["matching_landings"], 0)

    def test_stop_only_counts_when_connected_without_transport_or_exclusions(self):
        path = ([field(394, y) for y in range(339, 299, -1)]
                + [field(x, 300) for x in range(395, 408)] + [field(407, 299)])
        directed = set(zip(path, path[1:]))
        result = self.measure(directed)
        self.assertTrue(result["from_observed_stop"])
        self.assertEqual(result["near_neighbor_hits"], 1)
        self.assertFalse(self.measure(directed, [field(400, 300)])["from_observed_stop"])
        self.assertFalse(self.measure({(q, p) for p, q in directed})["from_observed_stop"])

    def test_far_end_and_unobserved_cells_are_not_a_walked_stop(self):
        with terrain(lambda p, q: (p, q) in {(regional.END, self.far), (self.far, field(407, 299))}):
            for point in (regional.START, regional.END, self.far, field(395, 339), self.arrival):
                with self.subTest(point=point), self.assertRaises(ValueError):
                    regional.boundary(self.facade, point, self.blocked)
        self.assertFalse(self.facade.commands)
