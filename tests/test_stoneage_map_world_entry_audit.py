import unittest
from types import SimpleNamespace as N
from unittest.mock import patch

from tests.test_stoneage_map_world_regional_replay import Facade, session
from tools.stoneage_map_world_entry_audit import inspect_remaining, reverse_entries, screen_exits
from tools.stoneage_singleplayer_domain import MapPosition as P
from tools.stoneage_singleplayer_world import LegacyWarpEdge as Edge


def topology(cells, edges):
    return N(legacy_warps=edges, is_valid_position=cells.__contains__,
             active_warp_at={e.source: e for e in edges if e.active}.get)


def east(a, b):
    return N(allowed=b.x > a.x, reason="west")


class ReverseEntryTests(unittest.TestCase):
    def test_forward_direction_only_and_warp_can_start_but_not_be_crossed(self):
        cells = [P(11, n, 0) for n in range(6)]
        topo = topology(set(cells), [Edge(cells[2], P(12, 0, 0)), Edge(cells[-1], P(13, 0, 0))])
        hits, stats = reverse_entries(topo, cells[-1], cells, east)
        self.assertEqual(hits, {cells[2]: 3, cells[3]: 2, cells[4]: 1})
        self.assertTrue(stats["search_exhausted"])
        self.assertTrue(stats["goal_is_landing"])
        self.assertEqual(reverse_entries(topo, cells[0], cells, east)[0], {})

    def test_budget_is_not_an_exhaustion_or_arrival(self):
        cells = [P(11, n, 0) for n in range(6)]
        topo = topology(set(cells), [])
        hits, stats = reverse_entries(topo, cells[-1], [cells[0]], east, limit=2)
        self.assertFalse(hits)
        self.assertFalse(stats["search_exhausted"])
        with self.assertRaisesRegex(ValueError, "outside"):
            reverse_entries(topo, cells[-1], [P(12, 0, 0)], east)
        with self.assertRaisesRegex(ValueError, "budget"):
            reverse_entries(topo, cells[-1], [], east, limit=True)

    def fixture(self, underfoot=False):
        old, room = P(11, 1, 0), P(12, 1, 0)
        gate, new, target = P(11, 6, 0), P(11, 5, 0), P(13, 0, 0)
        other = P(12, 0, 0)
        edges = [Edge(room if underfoot else other, new), Edge(gate, target)]
        top = topology({old, room, other, gate, new, target}, edges)
        saved = {"old":session(500, old), "room":session(500, room)}
        a, b = Facade(saved, top), Facade(saved, top)
        self.retained = {"old":old, "room":room}
        return a, b, saved["old"]

    def test_new_saved_entrance_precedes_actual_walk(self):
        with patch("tools.stoneage_runtime_dynamic_occupancy.resolve_runtime_collision_with_occupancy",
                   return_value=N(decision=N(allowed=True, reason=None))):
            for underfoot in (False, True):
                a, b, root = self.fixture(underfoot)
                r = inspect_remaining(a, b, self.retained, {(11, 1, 0, 13)}, root, {11, 12, 13}, [1])
                self.assertEqual(r["newly_verified_floor_ids"], [13])
                self.assertEqual(r["remaining_candidate_floor_ids"], [])
                alt, = r["alternate_attempts"]
                self.assertEqual(alt["actual_commands"], 2 if underfoot else 1)
                self.assertTrue(alt["independent_disk_reopen_verified"])
                leg, = r["expansion"]["attempts"]
                self.assertEqual(leg["origin_save"], alt["destination_save"])
                self.assertEqual(leg["destination"], [13, 0, 0])
                self.assertFalse(r["native_precedence_verified"])
                self.assertEqual(len(self.retained), 2)

    def test_occupancy_is_queried_at_destination_and_denial_retained(self):
        a, b, root = self.fixture()
        a.coordinator.occupancy_registry.query = lambda p: N(occupants=(p,))
        def denied(**kw):
            self.assertEqual(kw["destination_occupants"], (kw["destination"],))
            return N(decision=N(allowed=False, reason="occupied"))
        with patch("tools.stoneage_runtime_dynamic_occupancy.resolve_runtime_collision_with_occupancy", denied):
            r = inspect_remaining(a, b, self.retained, set(), root, {11, 12, 13}, [1])
        self.assertEqual(r["screens"][0]["goal_rejections"], {"occupied": 1})
        self.assertEqual(r["newly_verified_floor_ids"], [])
        self.assertNotIn("expansion", r)
        self.assertEqual(set(a.saves), set(self.retained))

    def test_unseen_and_timed_origins_do_not_grant_candidate(self):
        a, b, root = self.fixture()
        topo = a.coordinator.topology
        entry, end = topo.legacy_warps
        topo.legacy_warps = [Edge(P(21, 0, 0), entry.destination), end,
                             Edge(entry.source, entry.destination, time_token="M"),
                             Edge(entry.source, entry.destination, active=False)]
        with patch("tools.stoneage_runtime_dynamic_occupancy.resolve_runtime_collision_with_occupancy",
                   return_value=N(decision=N(allowed=True))):
            rows, trials = screen_exits(a.coordinator, self.retained, {13})
        self.assertEqual(trials, [])
        self.assertEqual(rows[0]["other_hits"], [[11, 5, 0]])

    def test_geometric_match_without_replay_is_never_counted(self):
        a, b, root = self.fixture()
        with patch("tools.stoneage_runtime_dynamic_occupancy.resolve_runtime_collision_with_occupancy",
                   return_value=N(decision=N(allowed=True))), \
             patch("tools.stoneage_map_world_regional_replay.planned_walk",
                   return_value=(None, (), 4, "CANONICAL_REPLAY_REFUSED", {})):
            result = inspect_remaining(a, b, self.retained, set(), root, {11, 12, 13}, [1])
        self.assertEqual(result["screens"][0]["matched_landing_count"], 1)
        self.assertEqual(result["alternate_attempts"][0]["status"], "CANONICAL_REPLAY_REFUSED")
        self.assertEqual(result["remaining_candidate_floor_ids"], [13])
        self.assertNotIn("expansion", result)
