from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_first_approaches as paths


class FirstApproachesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = paths._sources()
        cls.departure = paths.birth.source_scope()
        cls.arrivals = paths.returned.source_scope()
        cls.tunnel = paths.field.source_scope()
        cls.report = paths.report()

    def _check(self, **changed):
        args = dict(sources=self.sources, samples=self.report["samples"], departure=self.departure,
                    arrivals=self.arrivals, tunnel=self.tunnel)
        args.update(changed)
        return paths._collect(**args)

    def test_six_routes_from_two_returned_positions(self):
        routes = self.report["routes"]
        self.assertEqual(len(routes), 6)
        self.assertEqual(len(self.report["segments"]), 11)
        self.assertEqual(len({r["walk_sha256"] for r in routes}), 6)
        self.assertFalse(any(self.report["limits"].values()))
        self.assertEqual([(r["birth"], r["number"], r["entry"], r["steps"], r["cardinal_steps"]) for r in routes],
                         [(3, 6, 1822, 585, 686), (3, 6, 1824, 583, 684), (3, 17, 1179, 1001, 1369),
                          (4, 6, 1822, 387, 531), (4, 6, 1824, 385, 529), (4, 17, 1179, 676, 884)])
        for r in routes:
            self.assertTrue(r["complete"])
            self.assertEqual(r["start"], [3006, 21, 16] if r["birth"] == 3 else [4006, 14, 20])
            self.assertEqual(r["placements"][:2], [4257, 1071] if r["birth"] == 3 else [4303, 1089])
            self.assertEqual(r["placements"][2:], [r["entry"]] if r["number"] == 6 else [1784, 1789, 1179])
            self.assertEqual((r["stand"], r["facing"]), ([20401, 12, 14], 0) if r["number"] == 6
                             else ([20801, 12, 63], 2))
            self.assertEqual(sum(r["segment_steps"]), r["steps"])
            self.assertEqual(sum(r["segment_cardinal"]), r["cardinal_steps"])
            self.assertTrue(all(0 < a <= b for a, b in zip(r["segment_steps"], r["segment_cardinal"], strict=True)))

    def test_return_landings_require_a_walk_not_an_immediate_reverse(self):
        actors, edges, _ = self.sources
        for route in paths._legs(edges).values():
            for previous, nxt in zip(route, route[1:]):
                reverse = edges[paths.REVERSE[previous[2]]]
                self.assertEqual(previous[3], reverse.source)
                self.assertEqual(nxt[0], previous[3])
                self.assertIn(nxt[0], actors)
                self.assertNotEqual(nxt[0], nxt[1])
                self.assertNotEqual(nxt[2], reverse.ref)
        for change in (dict(source=edges[1179].destination), dict(condition="M")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                paths._legs({**edges, 1179: edges[1179]._replace(**change)})

    def test_occupied_stand_or_incorrect_facing_cannot_pass(self):
        rows, _, _ = paths.birth._sources()
        actors = dict(self.sources[0])
        key, path, stand, facing = paths.SITES[17]
        with self.assertRaises(ValueError):
            paths._sites(rows, {**actors, stand: [key]})
        with patch.dict(paths.SITES, {17: (key, path, stand, facing+1)}), self.assertRaises(ValueError):
            paths._sites(rows, actors)

    def test_changed_distance_or_swapped_equal_length_entrances(self):
        changed = deepcopy(self.report["samples"])
        changed[1], changed[3] = changed[3], changed[1]
        with self.assertRaises(ValueError):
            self._check(samples=changed)
        changed = deepcopy(self.report["samples"])
        changed[0][0][0] -= 1
        with self.assertRaises(ValueError):
            self._check(samples=changed)

    def test_wrong_return_position_prefix_or_transit_is_rejected(self):
        arrivals = deepcopy(self.arrivals)
        arrivals["routes"][0]["stand"][1] += 1
        with self.assertRaises(ValueError):
            self._check(arrivals=arrivals)
        departure = deepcopy(self.departure)
        departure["routes"][1]["placements"][1] = 1071
        with self.assertRaises(ValueError):
            self._check(departure=departure)
        tunnel = deepcopy(self.tunnel)
        tunnel["segments"][6]["placement"] = 1786
        with self.assertRaises(ValueError):
            self._check(tunnel=tunnel)

    def test_missing_mapset_does_not_use_saved_measurements(self):
        with patch.object(paths, "checked", side_effect=ValueError("missing mapset")), \
                self.assertRaisesRegex(ValueError, "missing mapset"):
            paths.report(".")
