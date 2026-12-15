import unittest
from unittest.mock import patch

from tools.stoneage_shadowed_branch_coordinate_access_probe import SelectedStaticMap
from tools.stoneage_shadowed_branch_fresh_start_coordinate_probe import MapSelection, WarpEdge
from tools import stoneage_shadowed_branch_fresh_start_dialogue_warp_bridge_probe as bridge
from tools.stoneage_shadowed_branch_fresh_start_dialogue_warp_bridge_probe import (
    FMWARPMAN,
    WARPMAN,
    DialogueWarp,
    _parse_points,
)


class FreshStartDialogueWarpBridgeProbeTests(unittest.TestCase):

    def test_share_only_within_one_catalog_and_one_effective_blocker_set(self):
        def select(catalog, mapset, floor):
            if floor not in catalog:
                return MapSelection(None, "MISSING", 0)
            row = SelectedStaticMap(floor, 3, 1, (True, mapset, True), "UNIQUE", "0"*64)
            return MapSelection(row, "UNIQUE", 0)

        with patch.object(bridge, "_select_from_catalog", side_effect=select) as reader:
            nav = bridge._navigation({1, 2}, True)
            blocked = {1: frozenset({(1,0)})}

            def reaches(spawn, blockers):
                return bridge._search(
                    spawn=spawn, award_floor=1, award_goals={(2,0)},
                    classic_by_floor={2: (WarpEdge(2,0,0,1,0,0),)},
                    dialogue_by_floor={}, allowed_dialogue=frozenset(),
                    navigation=nav, blockers=blockers,
                ).reachable

            # Origin exception, crossing from elsewhere and the static model
            # must remain independent regardless of the query order.
            for _ in range(2):
                self.assertTrue(reaches((1,1,0), blocked))
                self.assertFalse(reaches((2,0,0), blocked))
                self.assertTrue(reaches((2,0,0), {}))
                self.assertFalse(reaches((1,0,0), blocked))
            self.assertEqual(reader.call_count, 2)
            self.assertIsNone(nav(3, frozenset()))
            self.assertIsNone(nav(3, frozenset({(0,0)})))
            self.assertEqual(reader.call_count, 3)
            nav = bridge._navigation({1, 2, 3}, False)
            self.assertFalse(reaches((1,0,0), {}))
            self.assertIsNotNone(nav(3, frozenset()))
            self.assertEqual(reader.call_count, 5)

    def test_parse_points_keeps_valid_triples(self):
        self.assertEqual(
            _parse_points(b"1,2,3;4,5,6"),
            ((1,2,3),(4,5,6)),
        )

    def test_parse_points_skips_invalid_or_nonpositive_floor(self):
        self.assertEqual(
            _parse_points(b"bad,2,3;0,4,5;7,8,9,extra"),
            ((7,8,9),),
        )

    def test_dialogue_warp_kind_is_restricted(self):
        DialogueWarp(WARPMAN,1,(1,1,1,1),2,3,4)
        DialogueWarp(FMWARPMAN,1,(1,1,1,1),2,3,4)
        with self.assertRaises(ValueError):
            DialogueWarp("Bus",1,(1,1,1,1),2,3,4)


if __name__=="__main__":
    unittest.main()
