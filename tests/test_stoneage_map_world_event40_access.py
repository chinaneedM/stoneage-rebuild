"""Public checks of derived data. The private collision replay runs separately."""
from copy import deepcopy
import json
import re
from types import SimpleNamespace as Record
from unittest import TestCase

from tools.stoneage_map_world_event40_access import (
    DELIVERY, DUNGEON, ENEMIES, GATES, INPUT_SHA, RECEIPT, SINK, SITES, STEPS, WARP,
    MapPosition, Screen, adjacent, char_index, enemy_rows, pinned, pinned_json,
    portal_index, run, serialize,
)
from tools.stoneage_map_world_region_frontier import GEOMETRY, read_pinned
from tools.stoneage_recovered25_npc_initial_occupancy import load_recovered25_npc_initial_occupancy_manifest


class SearchTests(TestCase):
    def test_only_one_active_destination_and_no_timed_shortcut(self):
        p = MapPosition(30008, 50, 54)
        a, b = (MapPosition(30016, x, 99) for x in (28, 29))
        first = Record(source=p, destination=a, active=True, time_token=None)
        other = Record(source=p, destination=b, active=False, time_token=None)
        topology = Record(legacy_warps=[first, other])
        self.assertEqual(portal_index(topology)[30008][50, 54], (30016, 28, 99))
        first.time_token = "held"
        self.assertIsNone(portal_index(topology)[30008][50, 54])
        other.active = True
        with self.assertRaisesRegex(ValueError, "duplicate active source"):
            portal_index(topology)

    def test_exclude_target_and_terminal_cells(self):
        seen = {(0, 1): 1, (1, 1): 0, (2, 2): 2}
        self.assertEqual(adjacent(seen, (1, 1), {(0, 1)}), (2, (2, 2)))
        self.assertIsNone(adjacent(seen, (1, 1), set(seen)))

    def test_return_search_stops_at_external_exit(self):
        start, reset, outside = (1, 0, 0), (1, 3, 3), (2, 0, 0)
        graph = {start: [((1, 1), reset, 3)], reset: [((3, 4), outside, 1)]}
        screen = Record(exits=graph.__getitem__)
        back, = Screen.returns(screen, start, {1})
        self.assertEqual(back["steps"], 4)
        self.assertEqual(back["legs"][-1]["target"], outside)
        graph[reset] = []
        self.assertEqual(Screen.returns(screen, start, {1}), [])

    def test_unqualified_archive_rejected_before_opening(self):
        with self.assertRaisesRegex(ValueError, "input identity"):
            run(RECEIPT)


class Event40EvidenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(RECEIPT.read_bytes())
        cls.chars = char_index()
        cls.enemies = pinned(ENEMIES, "3d827b98d00c3caa6e779f34a36d28bd70945b75")
        cls.story = pinned(SITES, "3924e900e265a957429aff2fbc7d51ac3dd5d937")
        cls.gates = {r["script_path"]: r["source_warp_coordinate_triples"][0]
                     for r in pinned_json(WARP)["source_control_segments"] if r["script_path"] in GATES}
        cls.active = {}
        pattern = r"^MATERIALIZABLE_WARP\|source=([\d,]+)\|placement=\d+\|destination=([\d,]+)\|conditional_time=0$"
        for src, dest in re.findall(pattern, read_pinned(GEOMETRY), re.M):
            cls.active.setdefault(tuple(map(int, src.split(","))), list(map(int, dest.split(","))))

    def test_scope_and_public_format(self):
        r = self.report
        self.assertEqual(serialize(r).encode(), RECEIPT.read_bytes())
        self.assertEqual(r["schema"], "stoneage.map-world.event40-access.r1")
        self.assertEqual(r["inputs_sha256"], INPUT_SHA)
        self.assertIs(r["static_only"], True)
        for key in ("candidate_selection_verified", "battle_executed", "event_executed",
                    "native_execution_verified", "player_created"):
            self.assertIs(r[key], False)
        self.assertEqual((r["conditional_transfers"], r["new_active_edges"], r["actual_arrivals"]), (0, 0, []))

    def test_seven_enemies_against_the_initial_projection(self):
        initial = load_recovered25_npc_initial_occupancy_manifest()
        actors = {r.position: r for r in initial.seedable_rows if r.functionset == "NPCEnemy"}
        expected = []
        for r, _, a in enemy_rows(self.chars, self.enemies):
            p = [r[5], *r[8][:2]]
            actor = actors[MapPosition(*p)]
            self.assertIs(actor.overable, True)
            self.assertEqual(actor.overability_classification, "INHERITED_DEFAULT_OVERABLE")
            expected.append(dict(point=p, placement=actor.placement_id, overable=True, argument=a[0],
                                 classification=actor.overability_classification, dieact=a[7],
                                 target=None if a[10] is None else a[10:13]))
        self.assertEqual(self.report["enemies"], sorted(expected, key=lambda x: x["placement"]))

    def test_reject_misbound_enemy_and_half_destination(self):
        bad = deepcopy(self.enemies)
        ref = next(r for r in bad["create_refs"] if r[3] == 30016)
        ref[8] = "0" * 64
        with self.assertRaisesRegex(ValueError, "identity drift"):
            list(enemy_rows(self.chars, bad))
        bad = deepcopy(self.enemies)
        next(a for a in bad["argument_files"] if a[0] == "300/sb_hpa.arg")[12] = None
        with self.assertRaisesRegex(ValueError, "partial enemy destination"):
            list(enemy_rows(self.chars, bad))

    def check_path(self, origin, path):
        point, total = origin, 0
        for leg in path["legs"]:
            p, q, n = leg["source"], leg["target"], leg["steps"]
            self.assertEqual(point[0], p[0])
            self.assertEqual(self.active[tuple(p)], q)
            self.assertGreaterEqual(n, max(2 if point == p else 1, abs(point[1]-p[1]), abs(point[2]-p[2])))
            point, total = q, total + n
        self.assertEqual(total, path["steps"])
        return point

    def test_four_landings_are_not_interchangeable(self):
        r = self.report["pickup"]
        self.assertEqual(r["anchor"], self.gates[GATES[0]])
        self.assertEqual(r["landings"], 30)
        source, = (s for s in self.story["repeated_NpcWarp_lists"] if s["script"] == SINK + "01")
        self.assertEqual(r["candidates"], source["one_verified_repeated_candidate_list"])
        self.assertEqual(r["placed"], [20309, 46, 45])
        pairs = []
        for row in r["rows"]:
            self.assertEqual(self.check_path(r["anchor"], row["path"]), row["origin"])
            self.assertEqual([x["target"] for x in row["comparisons"]], r["candidates"])
            self.assertTrue(all(x["guard_excluded"] is None for x in row["comparisons"]))
            hit, = (x for x in row["comparisons"] if x["initial"] is not None)
            n, xy = hit["initial"]
            self.assertIn(tuple(a-b for a, b in zip(xy, hit["target"][1:], strict=True)), STEPS)
            self.assertEqual(hit["back_to_landing"], n)
            self.assertIsNone(hit["return_with_guard_excluded"])
            pairs.append((row["path"]["legs"][-1]["source"][0], hit["target"][1:], n))
            if hit["target"] == r["placed"]:
                back, = hit["outbound"]
                self.assertEqual(self.check_path([20309, *xy], back), [200, 501, 647])
                self.assertEqual((row["path"]["steps"], back["steps"]), (811, 1067))
            else:
                self.assertNotIn("outbound", hit)
        self.assertCountEqual(pairs, [(20304, [18, 13], 17), (20305, [32, 28], 15),
                                      (20307, [46, 45], 29), (20308, [55, 49], 21)])
        self.assertCountEqual([row["guard"] for row in r["rows"]],
                              [e["point"] for e in self.report["enemies"] if e["point"][0] == 20309])

    def test_gate_segments_and_returns_remain_separate(self):
        r = self.report
        enemies = {e["point"][0]: e for e in r["enemies"] if e["target"]}
        for i, f in enumerate((30007, 30009)):
            outer, center = r["outer"][i], r["center"][i]
            self.assertEqual(outer["anchor"], self.gates[GATES[i+1]])
            self.assertEqual(outer["floors"], list(range(30001, 30008) if i == 0 else range(30009, 30016)))
            self.assertEqual((outer["path"]["steps"], outer["approach"][0], center["path"]["steps"]),
                             ((543, 9, 182), (518, 51, 30))[i])
            self.assertEqual(outer["guard"], enemies[f]["point"])
            self.assertEqual(center["anchor"], enemies[f]["target"])
            self.assertEqual(center["guard"], enemies[30016]["point"])
            self.assertEqual(set(center["floors"]), DELIVERY)
            self.assertEqual(center["landing"], [30016, 28, 99])
            self.assertEqual(center["delivery_checks"], [
                dict(landing=[30016, 26, 70], adjacent=None), dict(landing=[30016, 28, 99], adjacent=None)])
            for entry in (outer, center):
                self.assertEqual(self.check_path(entry["anchor"], entry["path"]), entry["landing"])
                self.assertEqual(len(entry["reset_hits"]), 3 if entry["guard"][0] == 30009 else 2)
                for xy, dest, n in entry["reset_hits"]:
                    self.assertEqual(self.active[(entry["landing"][0], *xy)], dest)
                    self.assertEqual([dest], entry["other_landings"])
                    self.assertGreater(n, 0)
        final = r["delivery"]
        self.assertEqual(final["anchor"], enemies[30016]["target"])
        self.assertEqual((final["target"], final["approach"]), ([30016, 26, 30], [32, [26, 31]]))
        self.assertEqual([(self.check_path([30016, 26, 31], p), p["steps"])
                          for p in final["outbound_excluding_guards"]],
                         [([30502, 45, 41], 797), ([30503, 26, 5], 664)])

    def test_two_source_rows_only_one_selected(self):
        source = pinned(DUNGEON, "c53a6991d281301877ac53194c4cfa8820462b22")
        rows = [r for r in source["rows"] if r["source_floor"] == 30008 and r["source_xy"] == [50, 54]]
        self.assertEqual([(r["ordinal"], [r["target_floor"], *r["target_xy"]]) for r in rows],
                         [(p["ordinal"], p["target"]) for p in self.report["branch"]])
        self.assertEqual([p["active"] for p in self.report["branch"]], [True, False])
