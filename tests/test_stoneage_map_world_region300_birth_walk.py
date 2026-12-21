"""Public planner tests and independent checks on the derived 300-region record."""
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json
from types import SimpleNamespace
from unittest import TestCase

from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_map_world_floor40_first_ingress import SITES, REGIONAL_SITE
from tools.stoneage_map_world_floor40_paid_return import (
    DESTINATIONS, FEE, PaidReturnReference, RETURN_SITES,
)
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_region300_birth_walk import (
    BRIDGE, ENTRY, EXIT, INPUT_DIGEST, PINS, REPORT, SHARED, baseline, prior, verify_charge,
)
from tools.stoneage_map_world_region300_paths import explore, itinerary, next_cell, next_leg, reversible
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json
from tools.stoneage_singleplayer_domain import MapPosition, PersistentPlayerState, PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state
from tools.stoneage_singleplayer_world import LegacyWarpEdge


def cell(floor, x):
    return MapPosition(floor, x, 0)


def tiny(*edges):
    by_source = {e.source: e for e in edges}
    return SimpleNamespace(active_warp_at=by_source.get,
                           is_valid_position=lambda p: 1 <= p.floor_id <= 3 and p.y == 0 and 0 <= p.x <= 4)


def forward(p, q):
    return q.x > p.x


class SearchTests(TestCase):
    def test_directed_return_keeps_issued_cell_separate_from_landing(self):
        a, x, b, y, end = cell(1, 0), cell(1, 1), cell(2, 1), cell(2, 2), cell(3, 0)
        graph = tiny(LegacyWarpEdge(x, b), LegacyWarpEdge(y, end))
        c = explore(graph, a, {1, 2}, end, set(), forward)
        self.assertEqual(c.positions, {a, b, end})
        self.assertEqual(c.triggers, {x, y})
        self.assertEqual(c.floor_ids, {1, 2})
        self.assertEqual(reversible(graph, c, end, forward), c.positions)
        plan, _ = itinerary(graph, a, end, c, set(), forward)
        self.assertEqual(plan, [((x,), b), ((y,), end)])

    def test_landing_on_exit_needs_positive_reentry(self):
        start, exit_cell, end = cell(1, 0), cell(1, 4), cell(3, 0)
        graph = tiny(LegacyWarpEdge(cell(1, 1), exit_cell), LegacyWarpEdge(exit_cell, end))
        allowed = lambda p, q: True
        c = explore(graph, start, {1}, end, set(), allowed)
        segments, _ = itinerary(graph, start, end, c, set(), allowed)
        self.assertEqual(segments, [((cell(1, 1), cell(1, 3), exit_cell), end)])
        self.assertNotIn(end, explore(graph, start, {1}, end, set(), forward).positions)

    def test_gate_hold_applies_to_a_command_and_to_its_destination(self):
        a, b, c = cell(1, 0), cell(1, 1), cell(2, 1)
        graph = tiny(LegacyWarpEdge(b, c))
        for blocked in ({b}, {c}):
            found = explore(graph, a, {1, 2}, cell(3, 2), blocked, forward)
            self.assertEqual(found.positions, {a})
            self.assertFalse(found.triggers)
        for args in (dict(active=False), dict(time_token="M")):
            self.assertIsNone(next_cell(tiny(LegacyWarpEdge(b, c, **args)), b, set()))
        with self.assertRaisesRegex(ValueError, "egress"):
            explore(graph, a, {1}, cell(3, 2), set(), forward)

    def test_cannot_use_exit_as_transit_or_combine_incompatible_forks(self):
        a, b, end = cell(1, 2), cell(2, 0), cell(3, 1)
        graph = tiny(LegacyWarpEdge(cell(1, 1), b), LegacyWarpEdge(cell(1, 3), end),
                     LegacyWarpEdge(cell(3, 2), cell(2, 4)))
        allowed = lambda p, q: True
        c = explore(graph, a, {1, 2}, end, set(), allowed)
        self.assertEqual(reversible(graph, c, end, allowed), {a, end})
        with self.assertRaisesRegex(ValueError, "lack a return"):
            itinerary(graph, a, end, c, set(), allowed)
        with self.assertRaisesRegex(ValueError, "continuous"):
            next_leg(graph, a, set(), {2}, {a, end, cell(2, 4)}, end, set(), forward)

    def test_cardinal_approach_stops_before_gate(self):
        a, gate, end = cell(1, 0), cell(1, 4), cell(3, 0)
        graph = tiny(LegacyWarpEdge(cell(1, 1), end))
        allowed = lambda p, q: True
        # Start on the far side of the exit, next to the single free approach.
        start = cell(1, 2)
        c = explore(graph, start, {1}, end, {gate}, allowed)
        legs, choices = itinerary(graph, start, end, c, {gate}, allowed)
        self.assertEqual(choices, {gate: {cell(1, 3)}})
        self.assertEqual([p for _, p in legs], [cell(1, 3), end])
        self.assertNotIn(a, c.positions)

    def test_verified_charge_rejects_drift_in_flags_balance_or_target(self):
        s = LocalRuntimeSessionState("test", "recovered25", 1, MapPosition(40, 13, 2),
                                     PersistentPlayerState(character=PlayerState({"level": 1, "gold": 601})))
        original = encode_persistent_state(s.player_state)
        view = SimpleNamespace(read_viewport=lambda current, radius: current.player_position)
        after, status, fee = PaidReturnReference(RETURN_SITES).dispatch(
            view, s, (13, 1), facing=(0, -1), confirmed=True)
        self.assertEqual(status, "REFERENCE_COMPLETE")
        verify_charge(s, after, original, DESTINATIONS[1], fee)
        for changed in (replace(after, player_position=EXIT), replace(after, player_state=s.player_state),
                        replace(after, world_flags=frozenset({"unexpected"})), replace(after, hometown_ordinal=2)):
            with self.assertRaises(ValueError):
                verify_charge(s, changed, original, DESTINATIONS[1], fee)
        with self.assertRaises(ValueError):
            verify_charge(s, after, original, DESTINATIONS[1], fee+1)


class RecordTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(pinned(REPORT, "424630c3f7529eb846c843cb16c6bd5ca689e808"))
        cls.graph, cls.region, cls.dependent = baseline()
        cls.trace = cls.data["region"]
        cls.held = {tuple(point) for point in cls.data["excluded_cells"]}
        cls.extra = {src: dst for src, dst, _ in SITES + (REGIONAL_SITE,)}
        cls.walked = set(cls.data["walked_regional_floors"])

    def test_prior_sources_and_coverage_boundaries(self):
        d = self.data
        self.assertEqual(d["input_blobs"], PINS)
        for key in PINS:
            prior(key)
        self.assertEqual(d["runtime_sha256"], INPUT_DIGEST)
        self.assertEqual((d["test_floors"], d["configured_edges"]), (1067, 2729))
        self.assertEqual(d["ordinary_base"], dict(floors=826, walked=193, graph=223))
        self.assertEqual(d["ordinary_base_additions"], [])
        self.assertEqual(d["new_active_edges"], 0)
        for field in ("production_topology_changed", "synthetic_relocation", "native_dialogue_verified",
                      "conditional_predicates_evaluated", "historical_encounters_verified",
                      "original_client_verified", "windows_verified"):
            self.assertIs(d[field], False)
        self.assertTrue(d["temporary_saves_only"] and d["refusal_and_wrong_facing_checked"])
        self.assertEqual(len(self.region), d["regional_floor_count"])
        self.assertEqual(len(self.walked), 68)
        self.assertEqual(set(d["held_floors"]), set(range(30301, 30308)) | {30701, 30702, 30703, 31706})
        self.assertEqual(self.region - self.walked, set(d["held_floors"]))
        self.assertEqual(self.dependent - self.walked, set(range(30301, 30308)))
        self.assertEqual(d["previous_shared_group_reached_without_overlap"], sorted(self.dependent & self.walked))

    def check_trace(self, start, crossings, offset=0):
        """Check each directed portal and lower bound between successive commands."""
        for step, source, target in crossings:
            self.assertGreater(step, offset)
            self.assertEqual(source[0], start[0])
            self.assertNotIn(tuple(source), self.held)
            self.assertNotIn(tuple(target), self.held)
            distance = max(abs(source[1]-start[1]), abs(source[2]-start[2]))
            self.assertGreaterEqual(step-offset, distance or 2)
            if tuple(source) in self.extra:
                self.assertEqual(tuple(target), self.extra[tuple(source)])
            else:
                edge = self.graph.active_warp_at(MapPosition(*source))
                self.assertIsNotNone(edge)
                self.assertTrue(edge.active and edge.time_token is None)
                self.assertEqual(position_row(edge.destination), target)
            start, offset = target, step
        return start, offset

    def test_shared_segment_is_one_directed_chain(self):
        crossings = self.trace["crossings"]
        self.assertEqual(len(crossings), 147)
        start, n = self.check_trace(position_row(ENTRY), crossings)
        self.assertEqual((start, n), (position_row(EXIT), self.trace["commands"]))
        self.assertEqual(n, 7922)
        self.assertEqual({q[0] for _, _, q in crossings[:-1]} | {ENTRY.floor_id}, self.walked)
        self.assertTrue(all(p[0] in self.region for _, p, _ in crossings))
        self.assertRegex(self.trace["command_sha256"], r"^[0-9a-f]{64}$")

    def test_four_fresh_births_and_conserved_debits(self):
        d = self.data
        self.assertEqual((d["reference_paid_operations_per_loop"], d["fee_per_transaction"]), (2, FEE))
        self.assertEqual(len(d["loops"]), 4)
        self.assertEqual([r["commands"] for r in d["loops"]], [9524, 9915, 8754, 9766])
        self.assertEqual(len({r["command_sha256"] for r in d["loops"]}), 4)
        for birth, r in enumerate(d["loops"], 1):
            self.assertEqual(r["start"][0], birth*1000+6)
            self.assertEqual(r["end"][0], r["start"][0])
            self.assertTrue(r["replay_and_reopen"])
            self.assertEqual(r["checkpoints"], 168)
            island = 100 if birth < 3 else 200
            ingress = 31401 if birth < 3 else 31501
            self.assertEqual([q[0] for _, _, q in r["outbound"]], [birth*1000, island, ingress, 40])
            self.assertEqual([q[0] for _, _, q in r["homebound"]], [island, birth*1000, birth*1000+6])
            at, step = self.check_trace(r["start"], r["outbound"])
            self.assertEqual(len(r["charges"]), 2)
            balance = d["initial_stone"]
            for i, idx in enumerate((1, 0 if birth < 3 else 2)):
                charge = r["charges"][i]
                p, q = charge["adjacent"], charge["site"]
                self.assertEqual(q, [40, *RETURN_SITES[idx]])
                self.assertEqual((at[0], p[0]), (40, 40))
                self.assertEqual(abs(p[1]-q[1])+abs(p[2]-q[2]), 1)
                self.assertGreaterEqual(charge["step"]-step, max(abs(at[1]-p[1]), abs(at[2]-p[2])))
                self.assertEqual(charge["target"], list(DESTINATIONS[idx]))
                balance -= FEE
                self.assertEqual((charge["debit"], charge["balance"]), (FEE, balance))
                if i == 0:
                    at, step = position_row(EXIT), charge["step"] + self.trace["commands"]
            self.assertEqual((r["balance"], r["balance"]+600), (balance, d["initial_stone"]))
            self.assertEqual(self.check_trace(charge["target"], r["homebound"], charge["step"]),
                             (r["end"], r["commands"]))

    def test_held_points_and_cardinal_stops(self):
        gates = prior("REGIONAL-REPLAY-20261218")["regional_gate_screen"]["rows"]
        self.assertEqual(self.held, {(r["floor"], *r["source_rect"][:2]) for r in gates})
        self.assertEqual(len(self.held), 14)
        self.assertEqual({tuple(x["source"]) for r in gates for x in r["active_ordinary_overlaps"]},
                         {tuple(position_row(p)) for p in SHARED})
        self.assertIn(tuple(position_row(BRIDGE)), self.held)
        stops = self.trace["cardinal_stops"]
        self.assertEqual(len(stops), 9)
        self.assertEqual(self.held - {tuple(g) for g, _, _ in stops},
                         {tuple(p) for p in self.data["no_cardinal_approach"]})
        for gate, standing, step in stops:
            previous = max((c for c in self.trace["crossings"] if c[0] < step), key=lambda c: c[0])
            following = min((c for c in self.trace["crossings"] if c[0] > step), key=lambda c: c[0])
            self.assertEqual({gate[0], previous[2][0], following[1][0]}, {standing[0]})
            self.assertNotIn(tuple(standing), self.held)
            self.assertEqual(abs(gate[1]-standing[1])+abs(gate[2]-standing[2]), 1)
            self.assertIsNone(self.graph.active_warp_at(MapPosition(*standing)))
        self.assertIn([[31705, 25, 8], [31705, 25, 9], 5280], stops)

    def test_control_cases_never_count_as_walked(self):
        a, b = set(range(30301, 30308)), {30701, 30702, 30703}
        expected = {"all_controls": (14, set()), "except_118": (13, b), "except_182": (13, a),
                    "except_247": (13, a), "three_only": (3, set()), "overlaps_only": (2, b),
                    "118_only": (1, a), "none": (0, a | b)}
        rows = self.data["coordinate_controls"]
        self.assertEqual(Counter(r["case"] for r in rows), Counter(expected.keys()))
        for r in rows:
            n, added = expected[r["case"]]
            self.assertEqual((r["excluded_count"], r["added_vs_all_controls"]), (n, sorted(added)))
            self.assertEqual(r["floor_count"], len(self.walked)+len(added))
            self.assertTrue(self.walked.isdisjoint(added))
        self.assertEqual((rows[0]["cells"], rows[0]["reachable_triggers"]), (116605, 223))
        report = self.data["blocked_31706"]
        self.assertEqual(report["reasons"], {"object_walkable_mode_0": 8})
        entrances = [e for e in self.graph.legacy_warps if e.active and e.time_token is None
                     and e.source.floor_id in self.region-{31706} and e.destination.floor_id == 31706]
        self.assertEqual([(position_row(e.source), position_row(e.destination)) for e in entrances],
                         [(report["source"], report["target"])])

    def test_held_predicate_identities_are_separate_from_walkability(self):
        catalog = pinned_json(WARP)
        rows = prior("REGIONAL-REPLAY-20261218")["regional_gate_screen"]["rows"]
        terms = {(300, 182, 162): "LV>64&ENDEV=4", (300, 247, 222): "LV>64&ENDEV=4",
                 (300, 118, 171): "LV>79&ENDEV=4", (31705, 25, 8): "ENDEV=28&NOWEV=31,ENDEV=28&ENDEV=31"}
        for point, literal in terms.items():
            row, = [r for r in rows if (r["floor"], *r["source_rect"][:2]) == point]
            record, = [s for s in catalog["source_control_segments"] if s["script_path"] == row["script"]]
            source, = [r for r in catalog["source_create_references"]
                       if r["original_source_script_path"] == row["script"]
                       and r["source_create_path"] == row["create"]
                       and r["source_create_brace_ordinal"] == row["index_ordinal"]]
            self.assertEqual(record["original_file_sha256"], source["original_source_script_sha256"])
            self.assertEqual(record["original_FREE_decoded_cp950_utf8_sha256"],
                             sha256(literal.encode("ascii")).hexdigest())
            self.assertEqual(record["source_warp_coordinate_triples"], [row["target"]])
            self.assertEqual(record["source_misc_numeric_fields"]["MONEY"], -1)
            edge = self.graph.active_warp_at(MapPosition(*point))
            if MapPosition(*point) in SHARED:
                self.assertEqual(position_row(edge.destination), row["target"])
            else:
                self.assertIsNone(edge)
