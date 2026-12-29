"""Public receipts and synthetic maps only. No private carrier or live sessions."""
from dataclasses import replace
import json
import unittest

from tools import stoneage_quest_exchange_station_routes as routes
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology, LegacyWarpEdge


def synthetic_topology():
    # Use the public directed edges but deliberately provide no terrain,
    # occupancy, character, interaction or private map data.
    base, _ = routes.access._classic()
    edges = [LegacyWarpEdge(MapPosition(*r.source), MapPosition(*r.destination))
             for r in base + routes.access._extension()]
    floors = {p.floor_id for e in edges for p in (e.source, e.destination)}
    floors.update(range(900000, 900000+1067-len(floors)))
    maps = {f: HistoricalMapDefinition(f, 4096, 4096) for f in floors}
    return HistoricalWorldTopology(maps, tuple(edges))


class ExchangeRoutesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topology = synthetic_topology()
        cls.physical, cls.report = routes.plan_routes(cls.topology)

    def test_public_data_covers_all_twelve_stations_without_a_walk_claim(self):
        physical, public = routes.plan_routes()
        self.assertEqual(self.physical, physical)
        self.assertFalse(public["summary"]["runtime_topology_checked"])
        self.assertTrue(self.report["summary"]["runtime_topology_checked"])
        self.assertEqual(public["stations"], self.report["stations"])
        self.assertEqual(public["handoffs"], self.report["handoffs"])
        self.assertEqual(json.loads(json.dumps(public)), public)
        self.assertFalse(public["physical_walk_verified"] or public["item_acquisition_verified"])
        self.assertEqual((public["summary"]["walks_executed"], public["summary"]["gates_executed"]), (0, 0))
        self.assertEqual((len(physical), sum(r["timed"] for r in physical)), (2826+90, 14))
        stations = public["stations"]
        self.assertEqual((len(stations), sum(not s["ticket"] for s in stations)), (12, 8))
        self.assertEqual(sorted(i for s in stations for i in s["cases"]), list(range(55)))
        self.assertEqual(public["summary"]["birth_status"], {
            routes.CANDIDATE: 12, routes.SEPARATED: 12, routes.ABSENT: 24})

    def test_herb_counters_are_the_only_non_ticket_birth_candidates(self):
        stations = self.report["stations"]
        starts = self.report["non_ticket_starts"]
        self.assertEqual(len(starts), 4)
        self.assertEqual({(r["hometown"], tuple(stations[r["station"]]["site"])) for r in starts},
                         {(i, pos) for i in (3, 4) for pos in ((3105, 14, 15), (3305, 12, 14))})
        for row in starts:
            site = stations[row["station"]]
            floor = site["site"][0]
            self.assertEqual(len(site["cases"]), 6)
            self.assertEqual(row["leg_targets"], [1000*row["hometown"], 200, floor-5, floor])
            current = 1000*row["hometown"]+6
            for target in row["leg_targets"]:
                self.assertTrue(any(r["source"][0] == current and r["target"][0] == target
                                    and not r["timed"] for r in self.physical))
                current = target

    def test_each_handoff_retains_both_site_keys_and_exact_case_indices(self):
        plans = routes.plans()
        stations = self.report["stations"]
        pairs = self.report["handoffs"]
        self.assertEqual(len(pairs), 28)
        self.assertEqual(self.report["summary"]["handoff_status"], {
            routes.CANDIDATE: 8, routes.SEPARATED: 8, routes.ABSENT: 12})
        self.assertEqual(len({(p["source_station"], p["target_station"]) for p in pairs}), 8)
        for row in pairs:
            src, dst = plans[row["source_case"]], plans[row["target_case"]]
            self.assertEqual(src.requested, dst.ids)
            self.assertEqual((src.site.key, dst.site.key), tuple(
                tuple(stations[row[tag]]["key"]) for tag in ("source_station", "target_station")))
            if row["status"] == routes.CANDIDATE:
                self.assertEqual({row["start"], row["goal"]}, {1012, 2012})
                self.assertEqual(row["leg_targets"], [row["start"]-12, 100, row["goal"]-12, row["goal"]])
            else:
                self.assertIsNone(row["leg_targets"])
                if row["status"] == routes.SEPARATED:
                    self.assertIn(10202, row["floor_path"])
                else:
                    self.assertEqual({row["start"], row["goal"]}, {10920, 20712})
                    self.assertFalse(row["floor_path"])

    def test_gate_approaches_and_departures_do_not_invent_a_link_between_them(self):
        gates = self.report["excluded_gates"]
        self.assertEqual([(r["source"][0], r["condition"], r["landing"][0]) for r in gates], [
            (100, "LV>0", 10601), (20710, "LV>0", 20711),
            (10913, "ITEM=2479", 10920), (20704, "ITEM=2480", 20712)])
        self.assertEqual([r["after_gate"]["leg_targets"] for r in gates],
                         [[10602, 10603, 10604, 10605], [20712], [], []])
        for gate in gates:
            self.assertFalse(gate["dispatched"])
            self.assertEqual(sum(r["status"] == routes.CANDIDATE for r in gate["approaches"]), 2)
            self.assertTrue(all(r["goal"] == gate["source"][0] for r in gate["approaches"]))
            for site in self.report["stations"]:
                if site["site"][0] == gate["station_floor"]:
                    self.assertTrue(all(r["status"] == routes.ABSENT for r in site["births"]))

    def test_rejects_extra_missing_retargeted_or_conditional_runtime_warps(self):
        graph = self.topology
        old = graph.legacy_warps
        for edges in (old[:-1], (replace(old[0], active=False), *old[1:]),
                      (replace(old[0], time_token="M"), *old[1:]),
                      (replace(old[0], destination=old[0].source), *old[1:]),
                      (*old, LegacyWarpEdge(MapPosition(1011, 0, 0), MapPosition(1000, 1, 2)))):
            with self.subTest(size=len(edges)), self.assertRaisesRegex(ValueError, "warp"):
                routes.plan_routes(replace(graph, legacy_warps=edges))

    def test_directional_exclusions_and_alternate_arrival_do_not_leak_into_other_floors(self):
        Edge = routes.access.Edge
        timed = Edge(0, (2, 3, 4), (5, 2, 1), "clock")
        a = Edge(1, (1, 2, 3), timed.source)
        b = Edge(2, timed.source, (3, 4, 5))
        self.assertEqual(routes._ordinary([a, b, timed], [timed], None), [])
        # Both paths enter floor 2. The first landing is separated from 3.
        c = Edge(3, (1, 0, 0), (2, 1, 1))
        d = Edge(4, (2, 0, 0), (3, 1, 1))
        e = Edge(5, (1, 1, 0), (4, 2, 2))
        f = Edge(6, (4, 0, 0), (2, 3, 3))
        graph = routes.access._graph([c, d, e, f])
        row = routes._route(graph, 1, 3, {c.destination: (1,)})
        self.assertEqual(row["floor_path"], [1, 2, 3])
        self.assertEqual(row["leg_targets"], [4, 2, 3])
        self.assertIsNone(routes._route(graph, 3, 1, {})["leg_targets"])
