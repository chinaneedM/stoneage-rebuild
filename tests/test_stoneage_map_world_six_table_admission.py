"""Protect the difference between search statistics and actual navigation."""
from copy import deepcopy
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tools.stoneage_map_world_six_table_admission import (
    CONTINUATION, MapPosition, check_legacy_path, compare_onward,
)


class CurrentContinuationTests(TestCase):
    def setUp(self):
        rows = json.loads(CONTINUATION.read_bytes())["result"]["rows"]
        self.old = next(r["continuation"] for r in rows if r["line"] == 537)
        self.active = deepcopy(self.old)

    def test_only_affected_search_work_can_change(self):
        self.active["legs"][1]["planner_expanded"] += 1
        delta = compare_onward(self.old, self.active, {4030})
        self.assertEqual(delta, [dict(floor=4030, expanded=[186,187], commands=[58,58])])
        with self.assertRaisesRegex(ValueError, "unexpected difference"):
            compare_onward(self.old, self.active, {3030})

    def test_changed_hop_landing_or_missing_leg_rejected(self):
        for key, value in (("target", 400), ("planner_status", "HELD"), ("local_transfers", 9)):
            current = deepcopy(self.old)
            current["legs"][1][key] = value
            with self.assertRaisesRegex(ValueError, "hop or status"):
                compare_onward(self.old, current, {4030})
        self.active["legs"].pop()
        with self.assertRaises(ValueError):
            compare_onward(self.old, self.active, {4030})
        self.active["end"][1] += 1
        with self.assertRaisesRegex(ValueError, "endpoint"):
            compare_onward(self.old, self.active, {4030})

    def test_old_path_stops_at_first_new_trigger_and_checks_its_landing(self):
        path = [MapPosition(1, x, 2) for x in range(3)]
        dest = MapPosition(2, 0, 0)
        changes = {path[1]: (7, dest)}
        with patch("tools.stoneage_map_world_preserved_corridors.replay") as replay:
            replay.return_value = SimpleNamespace(player_position=dest)
            result = check_legacy_path(1, 2, 3, path, changes, self.old)
            replay.assert_called_once_with(1, 2, 3, path[:2])
            self.assertEqual(result, dict(command=2, line=7))
            replay.return_value = SimpleNamespace(player_position=path[1])
            with self.assertRaisesRegex(ValueError, "redirect"):
                check_legacy_path(1, 2, 3, path, changes, self.old)
