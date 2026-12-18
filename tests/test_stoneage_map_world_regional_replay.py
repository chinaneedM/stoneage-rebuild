"""Small synthetic topology. A second entry on one floor can reach another exit."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as N
import unittest
from unittest.mock import patch

from tests.test_stoneage_map_world_airplane_reference import session
from tools import stoneage_map_world_regional_replay as audit
from tools.stoneage_map_world_priority_ingress_walk import expand_priority_arrivals
from tools.stoneage_singleplayer_domain import MapPosition as Pos
from tools.stoneage_singleplayer_world import LegacyWarpEdge as Edge


class Facade:
    def __init__(self, saves, topology):
        self.saves = saves
        self.coordinator = N(topology=topology, stack=N(collision_router=None),
                             occupancy_registry=N(query=lambda p: N(occupants=())))

    def continue_game(self, key):
        return self.saves[key]

    def save_game(self, key, state):
        if key in self.saves:
            raise AssertionError("save reused")
        self.saves[key] = state

    def read_viewport(self, state, radius):
        return state.player_position, radius

    def move_one_cell(self, state, *, destination):
        origin = state.player_position
        assert origin.floor_id == destination.floor_id
        assert max(abs(origin.x-destination.x), abs(origin.y-destination.y)) == 1
        edge = self.coordinator.topology.active_warp_at(destination)
        end = destination if edge is None else edge.destination
        return N(session=replace(state, player_position=end),
                 resolution=N(moved=True, warp_triggered=edge is not None, encounter_suppressed=True))


class RegionalReplayTests(unittest.TestCase):
    def setUp(self):
        root = audit.TARGET
        self.first = Pos(300, 1, 0)
        self.next = Pos(12345, 5, 5)
        self.edges = (
            Edge(Pos(root.floor_id, root.x + 1, root.y), self.first),
            Edge(Pos(300, 2, 0), audit.LAST_ROOM), Edge(audit.EXIT, audit.LANDING),
            Edge(Pos(300, audit.LANDING.x + 1, audit.LANDING.y), self.next),
        )
        cells = {root, self.first, self.next, audit.LANDING, *(e.source for e in self.edges)}
        cells.update(Pos(audit.LAST_ROOM.floor_id, x, y) for x in range(10, 40) for y in range(4, 10))
        topology = N(legacy_warps=self.edges, is_valid_position=cells.__contains__,
                     active_warp_at={e.source: e for e in self.edges}.get)
        self.saves = {audit.ROOT_SAVE: session(400, root)}
        self.a, self.b = Facade(self.saves, topology), Facade(self.saves, topology)
        self.receipt = dict(status="REVERSE_REFERENCE_ENDPOINT", arrival_save=audit.ROOT_SAVE,
                            arrival=audit.position(root), fee=audit.FEE, only_gold_changed=True,
                            reference_arrival_floor_ids=[root.floor_id], native_transport_execution=False,
                            desktop_enabled=False, new_active_edges=0, **dict.fromkeys(audit.VERIFIED, True))
        resolver = patch("tools.stoneage_runtime_dynamic_occupancy.resolve_runtime_collision_with_occupancy",
                         return_value=N(decision=N(allowed=True, reason=None)))
        resolver.start()
        self.addCleanup(resolver.stop)
        self.batch = expand_priority_arrivals(self.a, self.b, {audit.ROOT_SAVE: root}, [1],
                                              save_prefix="reverse5100-frontier")
        self.batch["reference_seed"] = True
        self.assertEqual(self.batch["newly_verified_floor_ids"], [300, 30205])
        self.assertEqual(self.batch["attempts"][-1]["status"], "DIRECTED_FRONTIER_EXHAUSTED")

    def run_batch(self):
        return audit.continue_region(self.a, self.b, self.receipt, self.batch, [1])

    def test_only_new_position_permits_retry_and_no_double_count(self):
        report = self.run_batch()
        self.assertEqual(report["newly_verified_floor_ids"], [self.next.floor_id])
        self.assertEqual(report["verified_reference_floor_ids"], [300, 5100, 12345, 30205])
        self.assertEqual(report["retained_position_count"], 5)
        self.assertEqual(report["remaining_candidate_floor_ids"], [])
        self.assertFalse(report["complete_world_verified"])
        leg = report["alternate_return"]
        # Weighted directed search need not return a shortest path.
        self.assertGreaterEqual(leg["actual_commands"], 29)
        self.assertEqual(leg["actual_commands"], leg["collision_planning"]["planned_commands"])
        rows = report["expansion"]["attempts"]
        self.assertEqual([r["origin_save"] for r in rows], [audit.RETURN_SAVE])
        self.assertEqual(self.saves[rows[0]["destination_save"]].player_state,
                         self.saves[audit.ROOT_SAVE].player_state)

    def test_no_verified_seed_or_crossed_reports(self):
        missing = dict(status="NOT_REACHED", reference_arrival_floor_ids=[])
        empty = dict(seed_arrivals=[], attempts=[], newly_verified_floor_ids=[])
        self.assertEqual(audit.continue_region(None, None, missing, empty, [1])["status"], "NO_VERIFIED_SEED")
        with self.assertRaisesRegex(ValueError, "unqualified"):
            audit.continue_region(None, None, missing, self.batch, [1])
        self.receipt["only_gold_changed"] = 1
        with self.assertRaisesRegex(ValueError, "reference evidence"):
            self.run_batch()

    def test_reject_broken_receipt_chain(self):
        for index, field, value in ((0, "origin_save", "unrelated"), (0, "destination_save", audit.ROOT_SAVE),
                                    (0, "actual_commands", 0), (1, "independent_disk_reopen_verified", False),
                                    (1, "payload_verified", 1), (-1, "destination_save", "failed")):
            with self.subTest(field=field):
                bad = deepcopy(self.batch)
                bad["attempts"][index][field] = value
                with self.assertRaises(ValueError):
                    audit.continue_region(self.a, self.b, self.receipt, bad, [1])
        self.batch["attempts"].append(self.batch["attempts"][-1])
        with self.assertRaisesRegex(ValueError, "repeated"):
            self.run_batch()

    def test_changed_character_or_return_edge(self):
        key = self.batch["attempts"][1]["destination_save"]
        original = self.saves[key]
        self.saves[key] = session(401, audit.LAST_ROOM)
        with self.assertRaisesRegex(ValueError, "paid state"):
            self.run_batch()
        self.saves[key] = original
        self.a.coordinator.topology.active_warp_at = lambda p: Edge(p, audit.LANDING, time_token="N")
        with self.assertRaisesRegex(ValueError, "return edge"):
            self.run_batch()

    def test_blocked_alternate_does_not_reuse_attempt_or_create_save(self):
        with patch.object(audit, "planned_walk", return_value=(None, (), 1, "DIRECTED_FRONTIER_EXHAUSTED", {})):
            result = self.run_batch()
        self.assertEqual(result["remaining_candidate_floor_ids"], [self.next.floor_id])
        self.assertEqual(result["expansion"]["attempts"], [])
        self.assertNotIn(audit.RETURN_SAVE, self.saves)

    def test_different_exits_to_the_same_floor_are_not_interchangeable(self):
        origin, old, new = Pos(30306, 1, 1), Pos(30305, 1, 1), Pos(30305, 5, 5)
        near, far = Pos(30306, 1, 2), Pos(30306, 3, 1)
        edges = (Edge(near, old), Edge(far, new))
        cells = {origin, near, far, Pos(30306, 2, 1), old, new}
        topo = N(legacy_warps=edges, active_warp_at={e.source:e for e in edges}.get,
                 is_valid_position=cells.__contains__)
        keys = {"a":origin, "b":old}
        saves = {key:session(400, p) for key, p in keys.items()}
        a, b = Facade(saves, topo), Facade(saves, topo)
        out = audit.alternate_wave(a, b, keys, set(), saves["a"], {30305, 30306}, [1])
        self.assertEqual(out["newly_verified_floor_ids"], [])
        self.assertEqual(out["retained_position_count"], 3)
        self.assertEqual([r["exit"] for r in out["alternate_attempts"]], [[30306, 3, 1]])
        self.assertEqual(out["alternate_attempts"][0]["actual_commands"], 2)
        self.assertEqual(audit.planned_walk(a, saves["a"], target_floor=30305,
                                            exact_source=Pos(30306, 0, 0))[3], "NO_ACTIVE_EDGE")
        with self.assertRaisesRegex(ValueError, "exact source"):
            audit.planned_walk(a, saves["a"], rect=(1, 1, 1, 1), exact_source=near)


class RegionalOverlapTests(unittest.TestCase):
    def test_only_actual_single_placement_and_template_match(self):
        from tools.stoneage_map_world_regional_overlap import matched_rectangles
        block = [(b"floorid", b"12"), (b"borncorner", b"7,9,7,9"),
                 (b"enemy", b"gate|file:test_12_1_2")]
        def find(rows, name=b"warpman"):
            return matched_rectangles([rows], {b"gate":name}, 12, "test_12_1_2")
        self.assertEqual(find(block), [(0, (7, 9, 7, 9))])
        self.assertEqual(find(block, b"warp"), [])
        self.assertEqual(find(block + [block[1]]), [])
        self.assertEqual(find(block[:-1] + [(b"enemy", b"gate|profile:test_12_1_2")]), [])

    def test_same_source_does_not_imply_same_destination_or_activation(self):
        from tools.stoneage_map_world_regional_overlap import overlaps
        p, q = Pos(12, 7, 9), Pos(13, 4, 1)
        edges = (Edge(p, q), Edge(p, q, active=False), Edge(p, q, time_token="N"),
                 Edge(Pos(14, 7, 9), q), Edge(Pos(12, 7, 10), q))
        self.assertEqual(overlaps(edges, 12, (7, 9, 7, 9), [13, 3, 1]),
                         [dict(source=[12, 7, 9], destination=[13, 4, 1], same_target=False)])
        self.assertTrue(overlaps(edges, 12, (7, 9, 7, 9), [13, 4, 1])[0]["same_target"])

    def test_source_match_is_read_only_and_rejects_digest_drift(self):
        from hashlib import sha256
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from tools.stoneage_map_world_regional_overlap import screen_region
        with TemporaryDirectory() as folder:
            root = Path(folder)
            create = b"# test\n{\nfloorid=12\nborncorner=7,9,7,9\nenemy=gate|file:test\n}\n"
            arg = b"FREE:LV>0\nWARP:13,4,1\n"
            (root / "c").write_bytes(create)
            (root / "test").write_bytes(arg)
            digest = sha256(arg).hexdigest()
            ref = dict(floor_id=12, source_create_path="c", source_create_brace_ordinal=0,
                       original_source_script_path="test", original_source_script_sha256=digest,
                       source_create_sha256=sha256(create).hexdigest())
            seg = dict(script_path="test", original_file_sha256=digest, source_condition_keywords={"LV":1},
                       source_warp_coordinate_triples=[[13, 4, 1]])
            data = dict(source_create_references=[ref], source_control_segments=[seg])
            topo = N(legacy_warps=(Edge(Pos(12, 7, 9), Pos(13, 4, 1)),))
            with patch("tools.stoneage_map_world_regional_overlap.pinned_json", return_value=data), \
                 patch("tools.stoneage_map_world_regional_overlap._template_functionsets",
                       return_value={b"gate":b"warpman"}):
                report = screen_region(root, topo, {12})
                self.assertEqual((report["verified_sources"], report["shared_source_rows"]), (1, 1))
                self.assertFalse(report["native_precedence_verified"])
                self.assertEqual(report["newly_verified_floor_ids"], [])
                (root / "test").write_bytes(arg + b"\n")
                with self.assertRaisesRegex(ValueError, "source identity"):
                    screen_region(root, topo, {12})


class SharedGateTests(unittest.TestCase):
    def test_reopened_origin_only_and_no_claim_for_missing_exit(self):
        room, portal, landing = Pos(30301, 40, 3), Pos(30301, 23, 37), Pos(300, 247, 222)
        old, dest = Pos(300, 3, 3), Pos(987, 4, 3)
        near = Pos(300, 248, 222)
        edges = (Edge(portal, landing), Edge(landing, portal), Edge(near, dest))
        cells = {landing, old, dest, near}
        cells.update(Pos(30301, 40, y) for y in range(3, 38))
        cells.update(Pos(30301, x, 37) for x in range(23, 41))
        top = N(legacy_warps=edges, active_warp_at={e.source:e for e in edges}.get,
                is_valid_position=cells.__contains__)
        retained = {"room":room, "old":old}
        saves = {key:session(400, pos) for key, pos in retained.items()}
        a, b = Facade(saves, top), Facade(saves, top)
        scope = {300, 30301, 987}
        skipped = audit.outer_return(a, b, {"old":old}, set(), saves["old"], scope, [1])
        self.assertNotIn("expansion", skipped)
        with patch("tools.stoneage_runtime_dynamic_occupancy.resolve_runtime_collision_with_occupancy",
                   return_value=N(decision=N(allowed=True, reason=None))):
            r = audit.outer_return(a, b, retained, {(300, 3, 3, 987)}, saves["old"], scope, [1])
        self.assertEqual(r["newly_verified_floor_ids"], [987])
        self.assertTrue(r["shared_gate_dependency"])
        self.assertFalse(r["native_precedence_verified"])
        self.assertEqual(r["expansion"]["attempts"][0]["origin_save"], r["return_leg"]["destination_save"])
        self.assertEqual(r["return_leg"]["destination"], [300, 247, 222])
        self.assertEqual(retained, {"room":room, "old":old})
