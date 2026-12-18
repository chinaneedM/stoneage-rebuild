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
