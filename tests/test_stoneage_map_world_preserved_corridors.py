"""Public regression checks. Real R3 bytes are required only for the two private CLIs."""
from collections import Counter, deque
import json
from types import SimpleNamespace
from unittest import TestCase

from tools.stoneage_map_world_mapwarp_frontier import receipt, scope
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_preserved_817 import INPUT_DIGEST
from tools.stoneage_map_world_preserved_817_exit import PRIOR, PRIOR_BLOB, REPORT as EXIT, corner_control
from tools.stoneage_map_world_preserved_corridors import (
    ACCESS, ACCESS_BLOB, REPORT, escape, local_transfer_path, ordinary_routes,
)
from tools.stoneage_map_world_r3_probe_stack import FRONTIER, FRONTIER_BLOB, incident_rows
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import LegacyWarpEdge


def point(x, floor=1):
    return MapPosition(floor, x, 0)


def corridor(*edges):
    index = {e.source: e for e in edges}
    return SimpleNamespace(is_valid_position=lambda p: p.floor_id == 1 and 0 <= p.x <= 6 and p.y == 0,
                           active_warp_at=index.get)


def allow(a, b):
    return True


class PlannerTests(TestCase):
    def test_input_is_the_portal_not_its_remote_landing(self):
        graph = corridor(LegacyWarpEdge(point(1), point(5)), LegacyWarpEdge(point(6), point(0, 2)))
        path, expanded, status = local_transfer_path(graph, point(0), 2, lambda a, b: a.x < b.x)
        self.assertEqual((path, expanded, status), ((point(1), point(6)), 2, "REACHED"))
        self.assertEqual(ordinary_routes(graph, point(0), allow), {point(1): (point(1),)})
        self.assertEqual(local_transfer_path(graph, point(0), 2, allow, limit=1)[2], "LIMIT")
        self.assertEqual(local_transfer_path(graph, point(0), 2, lambda a, b: b.x < a.x)[2], "EXHAUSTED")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            ordinary_routes(corridor(), point(0), allow, limit=1)

    def test_landing_on_a_source_requires_positive_reentry(self):
        graph = corridor(LegacyWarpEdge(point(0), point(0, 2)))
        self.assertEqual(ordinary_routes(graph, point(0), allow)[point(0)], (point(1), point(0)))
        self.assertEqual(local_transfer_path(graph, point(0), 2, allow)[0], (point(1), point(0)))
        self.assertEqual(ordinary_routes(graph, point(0), lambda a, b: b.x > a.x), {})

    def test_no_third_floor_no_timed_edge_and_no_repeating_cycle(self):
        for edge in (LegacyWarpEdge(point(1), point(3, 3)),
                     LegacyWarpEdge(point(1), point(5), time_token="M"),
                     LegacyWarpEdge(point(1), point(5), active=False),
                     LegacyWarpEdge(point(1), point(0))):
            graph = corridor(edge, LegacyWarpEdge(point(6), point(0, 2)))
            with self.subTest(edge=edge):
                self.assertEqual(local_transfer_path(graph, point(0), 2, allow), ((), 1, "EXHAUSTED"))
        with self.assertRaises(ValueError):
            local_transfer_path(corridor(), point(0), 1, allow)

    def test_minimum_transfers_or_cycle(self):
        links = {10: {11, 12}, 11: {10, 12}, 12: {13}, 13: set(), 14: {14}}
        self.assertEqual(escape(links, 10, {13}), (12, 13))
        self.assertEqual(escape(links, 13, {13}), ())
        self.assertIsNone(escape(links, 14, {13}))

    def test_corner_control_needs_both_sides_and_the_destination(self):
        p, q = point(0), MapPosition(1, 1, 1)
        for blocked in ((0, 1), (1, 0), (1, 1), (3, 3)):
            grid = SimpleNamespace(blocked_at=lambda x, y: (x, y) == blocked)
            self.assertEqual(corner_control(grid, p, q), blocked == (3, 3))
            self.assertEqual(corner_control(grid, p, point(1)), blocked != (1, 0))
        with self.assertRaises(ValueError):
            corner_control(grid, p, point(3))

    def test_input_direction_hash_and_global_competition(self):
        pairs = json.loads(pinned(FRONTIER, FRONTIER_BLOB))["preserved_incident_pairs"]
        rows = [dict(line=n, origin=(f, n, 2), destination=(t, 5, 4), line_sha256=s,
                     flags=("NONE", "NULL", "NULL")) for n, _, f, t, s in pairs]
        self.assertEqual(incident_rows(rows), rows)
        for bad in (rows + [dict(rows[0], line=5000, destination=(100, 1, 2))],
                    [dict(rows[0], destination=(1, 5, 4))] + rows[1:],
                    [dict(rows[0], line_sha256="x")] + rows[1:]):
            with self.assertRaises(ValueError):
                incident_rows(bad)


class EvidenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph, cls.allowed, cls.visited, cls.ordinary, _ = scope()
        cls.frontier = json.loads(pinned(FRONTIER, FRONTIER_BLOB))
        cls.prior = json.loads(pinned(PRIOR, PRIOR_BLOB))
        cls.exit = json.loads(pinned(EXIT, "ff7e46c06794bb3b14ef8ef29a6101373d215fe2"))
        cls.report = json.loads(pinned(REPORT, "c37381be84c679114287b3420347f22a5db36e37"))
        cls.rows = {r["line"]: r for r in cls.report["rows"]}

    def test_no_promotion_and_separate_seeds(self):
        self.assertEqual((len(self.graph.maps), len(self.graph.legacy_warps)), (826, 2724))
        self.assertEqual((len(self.visited), len(self.ordinary)), (193, 223))
        self.assertEqual(self.report["frontier_blob"], FRONTIER_BLOB)
        self.assertFalse(self.report["birth_route_verified"])
        self.assertTrue(self.report["independent_replay"])
        self.assertFalse(self.exit["ordinary_return_verified"] or self.exit["scripted_event_semantics_verified"])
        for report, synthetic in ((self.report, True), (self.exit, False)):
            self.assertIs(report["synthetic_test_origins"], synthetic)
            self.assertEqual(report["runtime_sha256"], INPUT_DIGEST)
            self.assertEqual((report["isolated_floors"], report["test_only_edges"]), (1067, 56))
            self.assertTrue(report["temporary_saves_only"])
            self.assertEqual(report["actual_arrivals"], [])
            self.assertEqual(report["new_active_edges"], 0)
            for key in ("production_topology_changed", "native_collision_verified",
                        "historical_encounters_verified", "official_deployment_verified"):
                self.assertIs(report[key], False)

    def test_817_component_and_routes_match_prior(self):
        r = self.exit
        self.assertEqual(r["prior_walk_blob"], PRIOR_BLOB)
        old = self.prior["verified_runs"]
        self.assertEqual(r["birth_paths"], [group["birth_path"] for group in old])
        self.assertEqual(r["birth_commands"], sum(a["command_count"] for g in old for a in g["rows"]))
        self.assertEqual((r["birth_commands"], r["verified_birth_runs"], r["event_disk_roundtrips"]),
                         (12360, 10, 10))
        c = r["component"]
        self.assertEqual((c["cells"], c["allowed"], c["blocked"], c["automatic_transfers"]), (56, 350, 98, 0))
        self.assertEqual(c["tested_steps"], c["cells"] * 8)
        self.assertEqual(c["tested_steps"], c["allowed"] + c["blocked"])
        self.assertEqual((r["client_49155_total"], r["client_49155_reachable"], r["steps_each_way"]), (20, 2, 6))
        self.assertEqual((r["landing"], r["other_reachable_event"]), ([817, 146, 19], [817, 144, 25]))
        refs = r["sources"]
        self.assertEqual((refs["npc_files"], refs["npc_ascii_numeric_hits"], refs["server_headers"],
                          refs["server_floor_matches"], refs["setup_numeric_hits"]), (2205, 0, 716, 0, 0))
        self.assertEqual(refs["nonmap_numeric_lines"]["mapwarp.txt"], list(range(2930, 2935)))

    def test_817_direction_control(self):
        for direction, counts in (("in", dict(both_allow=27, client_only=13)),
                                  ("out", dict(both_allow=19, client_only=5, both_block=16))):
            rows = [r for r in self.exit["source_static_steps"] if r["direction"] == direction]
            self.assertEqual([r["line"] for r in rows], list(range(2930, 2935)))
            total = Counter()
            for row in rows:
                self.assertEqual(sum(row["outcomes"].values()), 8)
                self.assertEqual(row["differences_with_corner_control"], 0)
                total.update(row["outcomes"])
            self.assertEqual(total, counts)

    def test_one_to_one_incident_membership_and_reentries(self):
        pairs = self.frontier["preserved_incident_pairs"]
        expected = {n: (a, b) for n, _, a, b, _ in pairs if b != 817}
        self.assertEqual({n: (r["origin"][0], r["landing"][0]) for n, r in self.rows.items()}, expected)
        self.assertEqual((len(self.report["rows"]), len(self.rows), self.report["tested"]), (51, 51, 51))
        self.assertEqual(self.report["same_floor"], sum(a == b for a, b in expected.values()))
        self.assertEqual(self.report["same_floor"], 10)
        self.assertEqual(len({tuple(r["landing"]) for r in self.rows.values()}), self.report["distinct_landings"])
        self.assertEqual(self.report["distinct_landings"], 43)
        by_source = {tuple(r["origin"]): n for n, r in self.rows.items()}
        self.assertEqual(len(by_source), 51)
        outcomes = Counter()
        for r in self.rows.values():
            for a, b in ((r["seed"], r["origin"]), (r["leave"], r["landing"])):
                self.assertEqual(a[0], b[0])
                self.assertIn(a[0], self.allowed)
                self.assertEqual(max(abs(a[1]-b[1]), abs(a[2]-b[2])), 1)
                self.assertNotIn(tuple(a), by_source)
                self.assertIsNone(self.graph.active_warp_at(MapPosition(*a)))
            line = by_source.get(tuple(r["landing"]))
            self.assertEqual(r["triggered_line"], line)
            dest = self.rows[line]["landing"] if line is not None else r["landing"]
            self.assertEqual(r["reentry_position"], dest)
            status = "NO_TRIGGER" if line is None else "RECIPROCAL" if dest == r["origin"] else "OTHER_DESTINATION"
            self.assertEqual(r["reentry"], status)
            outcomes[status] += 1
        self.assertEqual(outcomes, self.report["reentries"])
        self.assertEqual(outcomes, dict(NO_TRIGGER=11, RECIPROCAL=38, OTHER_DESTINATION=2))
        self.assertEqual([n for n, r in self.rows.items() if r["reentry"] == "OTHER_DESTINATION"], [416, 417])

    def test_record_graph_reverse_distances_and_all_replayed_chains(self):
        links = {n: dict(r["next_steps"]) for n, r in self.rows.items()}
        self.assertEqual(sum(map(len, links.values())), 115)
        self.assertEqual(self.report["continuation_replays"], 115)
        sources = {r["origin"][0] for r in self.rows.values()}
        dist = {n: 0 for n, r in self.rows.items() if r["landing"][0] not in sources}
        queue = deque(dist)
        while queue:
            v = queue.popleft()
            for n, steps in links.items():
                if v in steps and n not in dist:
                    dist[n] = dist[v]+1
                    queue.append(n)
        self.assertEqual(dist.keys(), self.rows.keys())
        counts = Counter()
        for n, r in self.rows.items():
            self.assertEqual(len(r["next_steps"]), len(links[n]))
            for other, length in links[n].items():
                self.assertEqual(self.rows[other]["origin"][0], r["landing"][0])
                self.assertGreater(length, 0)
            self.assertEqual(len(r["further_lines"]), dist[n])
            steps = 0
            for other in r["further_lines"]:
                steps += links[n][other]
                n = other
            self.assertEqual(dist[n], 0)
            self.assertEqual(steps, r["further_commands"])
            self.assertEqual(self.rows[n]["landing"][0], r["terminal"])
            counts[str(r["terminal"])] += 1
        self.assertEqual(counts, self.report["terminal_counts"])
        self.assertEqual(counts, {"30016": 37, "117": 9, "5106": 3, "1000": 2})

    def test_baseline_continuations_and_local_transfer(self):
        onward = self.report["onward"]
        self.assertEqual((onward["baseline_floors"], onward["reopened_slots"],
                          onward["unique_terminal_positions"]), (826, 51, 4))
        paths = onward["continuations"]
        self.assertEqual([(r["start"][0], r["end"][0], r["commands"]) for r in paths],
                         [(1000, 1006, 49), (5106, 300, 71), (30016, 300, 856)])
        edges = {(e.source.floor_id, e.destination.floor_id) for e in self.graph.legacy_warps
                 if e.active and e.time_token is None}
        for path in paths:
            floor = path["start"][0]
            self.assertEqual(path["commands"], sum(a["commands"] for a in path["legs"]))
            for leg in path["legs"]:
                self.assertEqual(leg["origin"], floor)
                self.assertIn((floor, leg["target"]), edges)
                floor = leg["target"]
                if leg["local_transfers"]:
                    self.assertIn((leg["origin"], leg["origin"]), edges)
            self.assertEqual(floor, path["end"][0])
        fallback, = [a for r in paths for a in r["legs"] if a["planner_status"] != "REACHED"]
        self.assertEqual(fallback, dict(origin=30007, target=30006, commands=9, local_transfers=1,
                                        planner_status="DIRECTED_FRONTIER_EXHAUSTED",
                                        planner_expanded=45, transfer_search_expanded=59))
        self.assertNotIn(300, self.ordinary)

    def test_gate_stops_adjacent_and_ordinary_controls_do_not_use_script_targets(self):
        gate = self.report["onward"]["approach_117"]
        self.assertEqual((gate["placement"], gate["adjacent"], gate["script_target"]),
                         ([117, 6, 5], [117, 6, 6], [110, 23, 27]))
        self.assertEqual((gate["commands"], gate["ordinary_departures"], gate["money_literal"]), (1068, 0, 1))
        self.assertTrue(gate["empty_free_field"] and gate["independent_replay"] and gate["disk_reopened"])
        self.assertFalse(any(gate[k] for k in ("dialogue_dispatched", "predicate_evaluated", "charged", "target_reached")))
        controls = self.report["onward"]["previous_ordinary_controls"]
        anchors = json.loads(pinned(ACCESS, ACCESS_BLOB))["gate_walk"]["rows"]
        attempts = receipt("BLOCKED-ORDINARY-FRONTIER-CI-20261220")["attempts"]
        targets = {a["origin_floor"]: a["target_floor"] for a in attempts}
        self.assertEqual([r["origin"] for r in controls], [r["origin"] for r in anchors])
        self.assertEqual(len(controls), 7)
        for row in controls:
            self.assertEqual(row["target"], targets[row["origin"][0]])
            self.assertEqual(row["outcome"], "EXHAUSTED")
            self.assertGreater(row["expanded"], 0)
