"""The public suite checks derived evidence. Private replay is a separate CLI."""
from collections import Counter
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from tools.stoneage_map_world_later_warp_crosscheck import LATER_BLOB, ORIGINAL_SHA, parse
from tools.stoneage_map_world_mapwarp_frontier import (
    REPORT, bounds, frontier, mapping, partition, pinned, preserved, prior_scope, reachable,
    scope, verify_witnesses,
)
from tools.stoneage_map_world_preserved_817 import (
    INPUT_DIGEST, REPORT as WALK, arguments, select,
)

FRONTIER_PIN = "78f71a4084b535ad223202beb6095dad4cd6627e"
WALK_PIN = "5b14d150115dbd0bccdf02c3cf44d103589be175"
LATER = os.environ.get("STONEAGE_LATER_MAPWARP")
LINES = list(range(2930, 2935))


def row(n, a, b):
    return dict(line=n, origin=(a, n, 1), destination=(b, 1, 1),
                flags=("NONE", "NULL", "NULL"), line_sha256=str(n))


class CensusControls(TestCase):
    def test_no_path_through_an_excluded_floor_or_backwards(self):
        arcs = [(1, 2), (2, 3), (4, 1), (1, 1)]
        self.assertEqual(reachable({1}, arcs, {1, 3, 4}), {1})
        self.assertEqual(reachable({1}, arcs, {1, 2, 3, 4}), {1, 2, 3})
        src = [row(n, a, b) for n, (a, b) in enumerate(arcs)]
        result = bounds(src, {1, 2, 3, 4}, {1}, {2, 3, 4}, {4})
        self.assertEqual(result["forward_tested"], [])
        self.assertEqual(result["reverse_tested"], [4])
        self.assertEqual(partition(src, {2, 3, 4, 5}),
                         dict(both=[2], source_only=[4], target_only=[3], absent=[5]))

    def test_duplicate_is_not_a_unique_cross_version_match(self):
        r = row(1, 8, 9)
        for other in ([], [r, dict(r, line=2)], [dict(r, destination=(1, 1, 1))]):
            with self.subTest(other=other), self.assertRaisesRegex(ValueError, "correspondence"):
                mapping([r], other)

    def test_candidate_rejected_when_a_competitor_is_outside_scope(self):
        class Empty:
            @staticmethod
            def active_warp_at(_):
                return None
        r = row(1, 1, 2)
        rival = dict(row(2, 1, 9), origin=r["origin"], flags=("NONE", "M", "NULL"))
        result = frontier([r, rival], Empty(), {1, 2}, {1}, {1}, {2: {}}, set())
        self.assertEqual(result["optimistic"]["forward_residual"], [2])
        self.assertEqual(result["unique_plain"]["forward_residual"], [])
        self.assertEqual(result["forward_crossings"][0]["source_lines"], [1, 2])

    def test_different_physical_lines_and_ordinals(self):
        records = parse(b"\nNONE:NULL:1,1,1:2,1,1:NULL\n\nNONE:NULL:2,1,1:1,1,1:NULL")
        self.assertEqual([(i, r["line"]) for i, r in enumerate(records, 1)], [(1, 2), (2, 4)])

    def test_collisions_and_replay_are_directional(self):
        a, b = (1, 3, 4), (2, 5, 6)
        seeds = [(1, 2, 4), (2, 6, 6)]
        origins = {a: [1], b: [2]}
        rows = [dict(row(n, p[0], q[0]), origin=p, destination=q, seed=seeds[n-1],
                     step_off=seeds[2-n], status="ISOLATED_ROUNDTRIP",
                     temporary_save_reopened=True, independent_return_replay=True)
                for n, (p, q) in enumerate(((a, b), (b, a)), 1)]
        points = [dict(point=p, steps=[dict(neighbor=s[1:], inward=True, outward=True)])
                  for p, s in zip([a, b], seeds)]
        index = {r["line"]: r for r in rows}
        self.assertEqual(verify_witnesses(rows, points, index, origins), {a, b})
        with self.assertRaisesRegex(ValueError, "reciprocal"):
            verify_witnesses(rows, points, index, {a: [1, 3], b: [2]})
        with self.assertRaisesRegex(ValueError, "neighbor"):
            verify_witnesses(rows, points, index, {**origins, seeds[0]: [3]})
        with self.assertRaisesRegex(ValueError, "roundtrip"):
            verify_witnesses([dict(rows[0], independent_return_replay=False), rows[1]], points, index, origins)
        wrong = deepcopy(points)
        wrong[1]["steps"][0]["outward"] = False
        with self.assertRaisesRegex(ValueError, "direction"):
            verify_witnesses(rows, wrong, index, origins)

    def test_missing_private_bytes_do_not_produce_a_pass(self):
        with TemporaryDirectory() as tmp:
            runtime = Path(tmp) / "runtime"
            runtime.mkdir()
            fake = runtime / "mapwarp.txt"
            fake.write_bytes(b"NONE:NULL:1,1,1:2,1,1:NULL")
            with self.assertRaisesRegex(ValueError, "table identity"):
                preserved(fake)
            with self.assertRaisesRegex(ValueError, "runtime inputs"):
                arguments(runtime, Path(tmp) / "saves")

    def test_new_exit_competitor_time_or_landing_requires_review(self):
        rows = [row(n, 200, 817) for n in LINES]
        self.assertEqual(select(rows), rows)
        for changed in [rows + [row(17, 817, 200)],
                        rows + [dict(row(18, 200, 100), origin=rows[0]["origin"])],
                        rows[:-1] + [dict(rows[-1], flags=("NONE", "M", "NULL"))],
                        rows[:-1] + [dict(rows[-1], destination=(817, 1, 2))]]:
            with self.assertRaisesRegex(ValueError, "817 source"):
                select(changed)


class EvidenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(pinned(REPORT, FRONTIER_PIN))
        cls.walk = json.loads(pinned(WALK, WALK_PIN))
        cls.topology, cls.allowed, cls.visited, cls.graph, cls.frames = scope()

    def test_census_partition_and_nonpromotion(self):
        data = self.data
        self.assertEqual((data["preserved_sha256"], data["later_git_blob"]), (ORIGINAL_SHA, LATER_BLOB))
        self.assertEqual((len(self.allowed), len(self.frames)), (1067, 226))
        self.assertFalse(data["production_topology_changed"] or data["official_deployment_verified"])
        self.assertEqual(data["actual_arrivals"], [])
        for name, counts, forward, strict in (
                ("preserved", (2981, 56, 13), [817], [817]),
                ("later", (5457, 1277, 133), [817, 1209, 8000, 8009], [817, 1209])):
            part = data[name]
            self.assertEqual((part["records"], part["incident_records"], part["touched"]), counts)
            self.assertEqual(Counter(f for group in part["roles"].values() for f in group),
                             Counter(self.frames.keys()))
            self.assertEqual(part["optimistic"]["forward_residual"], forward)
            self.assertEqual(part["unique_plain"]["forward_residual"], strict)
            self.assertEqual(part["optimistic"]["forward_tested"], [])
            self.assertEqual(part["optimistic"]["reverse_tested"], [])
        self.assertEqual(data["preserved"]["optimistic"]["reverse_residual"], [148])
        earlier = data["preserved"]["forward_crossings"]
        self.assertEqual([q["line"] for q in earlier], LINES)
        self.assertTrue(all(not q["reverse_lines"] and not q["active_base_source"] for q in earlier))
        later = {q["line"]: q for q in data["later"]["forward_crossings"]}
        self.assertEqual(later[4238]["reverse_lines"], [4241])
        self.assertEqual(later[4262]["source_lines"], [4262, 4264])
        self.assertEqual(later[4280]["source_lines"], [4280, 4282])
        self.assertEqual([later[n]["ordinal"] for n in (5011, 5012)], [5008, 5009])

    @skipUnless(LATER, "set STONEAGE_LATER_MAPWARP to replay the entire later table")
    def test_full_later_replay_and_preserved_line_correspondence(self):
        later = parse(pinned(Path(LATER), LATER_BLOB))
        tested, old_slice = prior_scope(later)
        self.assertEqual(sorted(tested), self.data["prior_test_only_floors"])
        actual = frontier(later, self.topology, self.allowed, self.visited, self.graph, self.frames, tested)
        self.assertEqual(actual, self.data["later"])
        # Verify the preserved projection against the public counterpart.
        # Only the private CLI can prove completeness against all 2981 source rows.
        index = {r["line"]: r for r in later}
        pairs = self.data["preserved_incident_pairs"]
        self.assertEqual(len({p[0] for p in pairs}), 56)
        self.assertEqual(len({p[1] for p in pairs} - old_slice), 56)
        projected = [dict(index[p[1]], line=p[0]) for p in pairs]
        self.assertEqual(mapping(projected, later), pairs)
        self.assertEqual(partition(projected, set(self.frames)), self.data["preserved"]["roles"])
        self.assertEqual([r["line"] for r in select(projected)], LINES)

    def test_private_witness_structure_and_version_boundary(self):
        w = self.walk
        self.assertEqual(w["runtime_sha256"], INPUT_DIGEST)
        self.assertEqual((w["test_floor_count"], w["test_only_edges"], w["new_active_edges"]), (827, 5, 0))
        self.assertFalse(w["return_route_verified"] or w["native_collision_verified"]
                         or w["production_topology_changed"] or w["synthetic_test_origins"])
        self.assertTrue(w["temporary_saves_only"])
        self.assertEqual(w["isolated_arrivals"], [817])
        self.assertNotIn(817, self.topology.maps)
        src = w["source_comparison"]
        self.assertEqual(src["server_sha256"], self.topology.maps[200].provenance.payload_sha256)
        self.assertFalse(src["runtime_event_plane"])
        self.assertEqual(sum(p["tile_equal"] for p in src["points"]), 1)
        self.assertTrue(all(p["client_event"] == 49152 and not p["radius8"]["exact"] for p in src["points"]))
        self.assertEqual([r["birth_path"][0] for r in w["blocked_births"]], [1006, 2006])
        self.assertTrue(all(r["status"] == "DIRECTED_FRONTIER_EXHAUSTED" and
                            r["ordinary_component_cells"] == 334 for r in w["blocked_births"]))
        self.assertEqual([r["birth_path"][0] for r in w["verified_runs"]], [3006, 4006])
        hashes = set()
        for b in w["verified_runs"]:
            self.assertEqual([r["line"] for r in b["rows"]], LINES)
            for r in b["rows"]:
                self.assertTrue(r["independent_birth_replay"] and r["disk_reopened"])
                self.assertEqual(r["landing_event"], 49155)
                self.assertEqual(len({(x, y) for x, y, back in r["departures"] if back}), 7)
                hashes.add(r["command_sha256"])
        self.assertEqual(len(hashes), 10)

    @skipUnless(LATER, "set STONEAGE_LATER_MAPWARP to replay the 64 remaining pairs")
    def test_both_sides_of_previous_missing_layout_batch(self):
        from tools.stoneage_map_world_reciprocal_endpoint_review import REPORT as REVIEW, screen
        later = parse(pinned(Path(LATER), LATER_BLOB))
        report = json.loads(pinned(REVIEW, "017a77d335d1bcc0371765c43b9cb52528a03890"))
        _, rows, held = screen(later)
        index = {tuple(r["origin"]): r["line"] for r in rows}
        pairs = {tuple(sorted([r["line"], index[tuple(r["destination"])]])) for r in rows}
        self.assertEqual(len(pairs), 48)
        self.assertEqual(sorted(pairs), [tuple(p) for p in report["matched_pairs"]])
        self.assertEqual(report["usable_pairs"], report["matched_pairs"])
        self.assertEqual(sorted(index.values()), [r[0] for r in report["rows"]])
        self.assertTrue(all(0 < both <= min(i, o) and max(i, o) <= 8 for _, i, o, both in report["rows"]))
        self.assertEqual([r["line"] for r in held], report["held_layout_lines"])
        self.assertEqual(len(held), 32)
        self.assertFalse(report["player_created"] or report["new_active_edges"] or report["runtime_transfers"])
        self.assertEqual(report["optimistic"]["forward_tested"], [])
        self.assertEqual(report["optimistic"]["reverse_tested"], [3015, 3016])
        # An origin collision hidden from the old 505-line slice disqualifies the result.
        duplicate = dict(next(q for q in later if q["line"] == rows[0]["line"]), line=9999)
        with self.assertRaisesRegex(ValueError, "full-file reciprocal"):
            screen(later + [duplicate])
