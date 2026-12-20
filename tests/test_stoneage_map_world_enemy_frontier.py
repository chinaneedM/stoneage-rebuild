"""Check the public source join and graph evidence without private map bytes."""
from collections import Counter
from copy import deepcopy
import json
from unittest import TestCase

from tools.stoneage_map_world_enemy_frontier import (
    CLASSIC, ENEMIES, INPUT_SHA, RECEIPT, census, char_index, pinned, route, serialize,
)
from tools.stoneage_map_world_event40_access import catalog_join
from tools.stoneage_map_world_region_frontier import COVERAGE, read_pinned
from tools.stoneage_recovered25_npc_initial_occupancy import load_recovered25_npc_initial_occupancy_manifest


class LocalApproachTests(TestCase):
    def test_same_floor_transfer_and_external_boundary(self):
        grid = (8, 1, lambda a, b: b[0] > a[0])
        origin, goal = (4, 0, 0), (4, 7, 0)
        result = route(origin, goal, {(2, 0): (4, 5, 0)}, grid)
        self.assertEqual(result["landings"], 2)
        self.assertEqual(result["approach"]["steps"], 3)
        self.assertEqual(result["approach"]["stand"], (6, 0))
        for exit_to in (None, (5, 5, 0)):
            self.assertIsNone(route(origin, goal, {(2, 0): exit_to}, grid)["approach"])

    def test_no_return_by_symmetry_or_automatic_retrigger(self):
        grid = (8, 1, lambda a, b: b[0] > a[0])
        result = route((4, 1, 0), (4, 7, 0), {(1, 0): (4, 6, 0), (3, 0): None}, grid)
        self.assertEqual(result["landings"], 1)
        self.assertIsNone(result["approach"])
        self.assertIsNone(route((4, 7, 0), (4, 0, 0), {}, grid)["approach"])

    def test_reject_invalid_anchors_and_landings(self):
        grid = (8, 1, lambda a, b: True)
        for start, goal, transfers in [
            ((4, 1, 0), (5, 1, 0), {}), ((4, 8, 0), (4, 7, 0), {}),
            ((4, 0, 0), (4, 7, 0), {(1, 0): (4, 7, 0)}),
        ]:
            with self.assertRaises(ValueError):
                route(start, goal, transfers, grid)


class FrontierTests(TestCase):
    @classmethod
    def setUpClass(cls):
        graph = json.loads(read_pinned(COVERAGE))["graph"]
        cls.base = set(graph["reachable_floor_ids"]) | set(graph["unreachable_floor_ids"])
        cls.chars = char_index()
        cls.catalog = pinned(ENEMIES, "3d827b98d00c3caa6e779f34a36d28bd70945b75")
        cls.report = json.loads(RECEIPT.read_bytes())
        cls.portals = pinned(CLASSIC, "e874e64b0cdd2c0b06838829ad666a242afb9727")["result"]["rows"]

    def test_complete_placement_partition_including_held_sources(self):
        got = census(self.chars, self.catalog, self.base)
        self.assertEqual(json.loads(json.dumps(got)), self.report["census"])
        self.assertEqual(got["counts"], dict(same_floor=229, within_base=17, from_expansion=1,
                                             to_expansion=1, no_transfer_action=29,
                                             custom_held=1, new_format_held=1))
        self.assertEqual((got["arguments"], sum(got["counts"].values())), (260, 279))
        self.assertEqual([(r["point"], r["target"]) for r in got["crossings"]],
                         [((30605, 7, 9), (30607, 7, 11)), ((30689, 46, 29), (30670, 15, 9))])

    def test_initial_registry_covers_only_the_761_floor_manifest(self):
        manifest = load_recovered25_npc_initial_occupancy_manifest()
        stable = set(manifest.projection.spawn_catalogue.world_geometry.world.topology.maps)
        self.assertTrue(stable < self.base)
        self.assertEqual(len(stable), 761)
        seeded = Counter((r.position.floor_id, r.position.x, r.position.y) for r in manifest.seedable_rows
                         if r.functionset == "NPCEnemy")
        original, unlocated = Counter(), []
        for r, _, arg in catalog_join(self.chars, self.catalog, self.catalog["create_refs"]):
            if r[7] is not None:
                self.assertEqual(r[7][:2], r[7][2:])
                xy = r[7][:2]
            elif r[8] is not None:
                self.assertEqual(r[8][2:], [1, 1])
                xy = r[8][:2]
            else:
                unlocated.append((r[5], arg[0].startswith("my/")))
                continue
            original[(r[5], *xy)] += 1
        self.assertEqual(unlocated, [(2000, True)])
        self.assertEqual((sum(original.values()), sum(seeded.values())), (278, 266))
        self.assertEqual(seeded, Counter({p: n for p, n in original.items() if p[0] in stable}))
        missing = original - seeded
        self.assertEqual(Counter(p[0] for p in missing.elements() if p[0] in self.base), {
            100: 4, 200: 1, 32020: 1, 30605: 1, 30691: 1, 30692: 1, 30693: 1, 30694: 1})
        self.assertEqual([p for p in missing if p[0] not in self.base], [(30689, 46, 29)])
        for link in self.report["census"]["crossings"]:
            self.assertEqual(missing[tuple(link["point"])], 1)

    def test_duplicate_and_outside_target_fail_closed(self):
        changed = deepcopy(self.catalog)
        changed["create_refs"][0] = changed["create_refs"][1]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            census(self.chars, changed, self.base)
        changed = deepcopy(self.catalog)
        next(a for a in changed["argument_files"] if a[0] == "king/event69_5.arg")[10] = 888888
        with self.assertRaisesRegex(ValueError, "destination"):
            census(self.chars, changed, self.base)

    def test_30607_return_is_a_candidate(self):
        first, second = self.report["segments"][:2]
        self.assertEqual(first["origin"], [30605, 7, 24])
        self.assertEqual(first["goal"], self.report["census"]["crossings"][0]["point"])
        self.assertEqual(second["origin"], self.report["census"]["crossings"][0]["target"])
        self.assertEqual(second["goal"], [30607, 7, 9])
        self.assertEqual((first["approach"]["steps"], second["approach"]["steps"]), (14, 1))
        portal, = (r for r in self.portals if r["source"][0] == 30607)
        self.assertEqual(portal["status"], "ORDINARY_GEOMETRY_CANDIDATE")
        self.assertEqual(second["exit"], dict(candidate_only=True, steps=14, source=portal["source"][1:3],
                                               destination=portal["destination"]))

    def test_seven_internal_transfers_keep_every_source_and_landing(self):
        section = self.report["segments"][2]
        portals = {tuple(r["source"][1:3]): r["destination"] for r in self.portals if r["source"][0] == 30689}
        self.assertEqual((len(portals), section["portal_sources"], section["landings"]), (32, 32, 26))
        self.assertEqual(section["origin"], [30689, 12, 34])
        self.assertEqual(section["goal"], self.report["census"]["crossings"][1]["point"])
        approach = section["approach"]
        self.assertEqual(len(approach["transfers"]), 7)
        seen = {tuple(section["origin"])}
        total = approach["local_steps"]
        for hop in approach["transfers"]:
            self.assertEqual(portals[tuple(hop["source"])], hop["target"])
            self.assertEqual(hop["target"][0], 30689)
            self.assertNotIn(tuple(hop["target"]), seen)
            seen.add(tuple(hop["target"]))
            self.assertGreater(hop["steps"], 0)
            total += hop["steps"]
        self.assertEqual((total, approach["steps"]), (85, 85))

    def test_30670_and_30695_are_independent_of_the_battle_outcome(self):
        last, gate = self.report["segments"][3:]
        self.assertEqual(last["origin"], self.report["census"]["crossings"][1]["target"])
        self.assertEqual(last["exit"], dict(candidate_only=False, source=[15, 29],
                                            destination=[30695, 41, 27], steps=23))
        self.assertEqual(last["exit"]["destination"], gate["origin"])
        self.assertEqual(gate["goal"], [30695, 31, 15])
        self.assertEqual([r["approach"]["steps"] for r in (last, gate)], [3, 11])

    def test_scope_and_adjacency(self):
        r = self.report
        self.assertEqual(serialize(r).encode(), RECEIPT.read_bytes())
        self.assertEqual((r["schema"], r["inputs_sha256"]), ("stoneage.map-world.enemy-frontier.r1", INPUT_SHA))
        self.assertEqual((r["new_active_edges"], r["actual_arrivals"]), (0, []))
        self.assertIs(r["static_only"], True)
        for key in ("events_evaluated", "native_warp_verified", "dynamic_occupancy_verified",
                    "battle_executed", "player_created"):
            self.assertIs(r[key], False)
        for leg in r["segments"]:
            self.assertGreater(leg["static_entry_directions"], 0)
            self.assertEqual(max(abs(a-b) for a, b in zip(leg["goal"][1:], leg["approach"]["stand"], strict=True)), 1)

    def test_missing_points_against_pinned_create_and_warp_indexes(self):
        from tools.stoneage_map_world_enemy_frontier import missing_occupancy_points
        from tools.stoneage_map_world_region_frontier import GEOMETRY
        import re
        graph = json.loads(read_pinned(COVERAGE))["graph"]
        manifest = load_recovered25_npc_initial_occupancy_manifest()
        stable = set(manifest.projection.spawn_catalogue.world_geometry.world.topology.maps)
        rows = missing_occupancy_points(self.chars, self.catalog, self.base, stable,
                                       set(graph["reachable_floor_ids"]))
        self.assertEqual(sum(r["base"] for r in rows), 11)
        self.assertEqual(sum(r["birth_graph"] for r in rows), 5)
        self.assertEqual(sum(r["dieact"] == 1 for r in rows), 7)
        self.assertEqual({r["target"][0] for r in rows if r["target"]},
                         {32021, 30607, 30696, 30697, 30698, 30699, 30670})
        ordinary = set()
        for line in read_pinned(GEOMETRY).splitlines():
            if not line.startswith("MATERIALIZABLE_WARP|"):
                continue
            m = re.fullmatch(r"MATERIALIZABLE_WARP\|source=(\d+,\d+,\d+)\|placement=\d+\|destination=(\d+,\d+,\d+)\|conditional_time=[01]", line)
            self.assertIsNotNone(m)
            ordinary.update(tuple(map(int, s.split(","))) for s in m.groups())
        for r in rows:
            f, x, y = r["point"]
            self.assertNotIn(r["point"], ordinary)
            for portal in self.portals:
                a, x1, y1, x2, y2 = portal["source"]
                self.assertFalse(a == f and x1 <= x <= x2 and y1 <= y <= y2)
                self.assertNotEqual(tuple(portal["destination"]), r["point"])
            hits = [c for c in self.chars["create_rows"] if c[5] == f and
                    ((c[7] is not None and c[7][0] <= x <= c[7][2] and c[7][1] <= y <= c[7][3])
                     or (c[8] is not None and c[8][:2] == [x, y]))]
            self.assertEqual([(c[0], c[1]) for c in hits], [(r["create"], r["ordinal"])])

    def test_static_point_entry_and_exit_are_directional(self):
        from tools.stoneage_map_world_enemy_frontier import cell_directions
        grid = (3, 1, lambda a, b: b[0] > a[0])
        self.assertEqual(cell_directions((1, 0, 0), grid), dict(entry=0, exit=1))
        self.assertEqual(cell_directions((1, 2, 0), grid), dict(entry=1, exit=0))
        with self.assertRaises(ValueError):
            cell_directions((1, 3, 0), grid)
