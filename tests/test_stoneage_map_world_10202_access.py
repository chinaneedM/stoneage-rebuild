import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from tools import stoneage_map_world_10202_roundtrips as trips
from tools.stoneage_singleplayer_domain import MapPosition
from hashlib import sha256
from tools.stoneage_map_world_10202_access import literal_gate

class AccessSourceTests(unittest.TestCase):
    def test_exact_predicate_and_destination(self):
        for cond in (b"ITEM=2422", b"LV>29"):
            digest = sha256(cond).hexdigest()
            good = b"FREE:"+cond+b"|MONEY:-1|WARP:10204,2,6"
            literal_gate(good, cond, (10204,2,6), digest)
            for bad in (good+b"|FREE:"+cond, good.replace(b"-1",b"0"),
                        good.replace(b"2,6",b"2,7"), good.replace(cond,cond+b"x")):
                with self.assertRaises(ValueError):
                    literal_gate(bad, cond, (10204,2,6), digest)
            with self.assertRaises(ValueError):
                literal_gate(good, cond, (10204,2,6), "wrong")


class RoundTripTests(unittest.TestCase):
    def setUp(self):
        self.site = MapPosition(10202, 22, 28)
        self.stop = MapPosition(10202, 22, 27)
        self.west = MapPosition(10202, 21, 28)
        self.behind = MapPosition(10202, 20, 28)
        self.state = SimpleNamespace(player_position=self.stop, hometown_ordinal=1)
        self.trip = Mock(current=self.state, replay=self.state)
        self.trip.graph.active_warp_at.return_value = None
        self.trip.graph.is_valid_position.return_value = True

    def test_only_one_cell_mutual_step_continues_home(self):
        held = {self.site}

        def move(path, mask):
            self.assertEqual((path, mask), ((self.behind, self.west), held))
            self.trip.current = SimpleNamespace(player_position=path[-1])

        self.trip.move.side_effect = move
        with patch.object(trips, "collision") as check, patch.object(trips, "plan") as planner:
            check.side_effect = lambda _, p, q: SimpleNamespace(allowed=(p, q) == (self.behind, self.west))
            planner.return_value = ((self.behind,), "PLANNED", {})
            rows = trips.facing_options(self.trip, self.site, 6, held)
        self.trip.move.assert_called_once()
        self.assertEqual(len(rows), 9)
        self.assertEqual([(r["standing"], r["last_direction"]) for r in rows if r["status"] == "WALKED"],
                         [([10202, 21, 28], 2)])

    def test_portal_or_occupied_backstep_cannot_count_as_an_approach(self):
        for portal in (True, False):
            self.trip.graph.active_warp_at.side_effect = lambda p: True if portal and p == self.behind else None
            held = {self.site} if portal else {self.site, self.behind}
            with patch.object(trips, "collision") as check, patch.object(trips, "plan") as planner:
                check.return_value.allowed = False
                with self.assertRaisesRegex(ValueError, "no one-cell"):
                    trips.facing_options(self.trip, self.site, 6, held)
                self.assertNotIn((self.trip.first.coordinator, self.behind, self.west),
                                 [c.args for c in check.call_args_list])
                planner.assert_not_called()
            self.trip.move.assert_not_called()

    def test_incomplete_search_and_invalid_direction_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "wrong approach"):
            trips.facing_options(self.trip, self.site, True, {self.site})
        with patch.object(trips, "collision") as check, patch.object(trips, "plan") as planner:
            check.return_value.allowed = True
            planner.return_value = (None, "PLANNING_BOUND_REACHED", {})
            with self.assertRaisesRegex(ValueError, "search incomplete"):
                trips.facing_options(self.trip, self.site, 6, {self.site})
        self.trip.move.assert_not_called()
