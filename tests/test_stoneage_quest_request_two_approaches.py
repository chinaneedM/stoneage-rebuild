from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_two_approaches as paths


class TwoApproaches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = paths._sources()
        with patch.object(paths, "checked", side_effect=AssertionError("unexpected private input")):
            cls.data = paths.report()

    def test_two_birth_stands_and_independent_crossings(self):
        routes = self.data["routes"]
        self.assertEqual([(r["origin"], r["to_site"], r["refs"], r["steps"], r["cardinal_steps"])
                          for r in routes], [(1, 22, [4054], 87, 129), (2, 21, [4184], 51, 53),
                                            (21, 22, [870, 856], 754, 951), (22, 21, [861, 866], 762, 950)])
        self.assertEqual([r["start"] for r in routes[:2]], [[1006, 15, 22], [2006, 20, 16]])
        stands = {21: ([2000, 55, 93], 0), 22: ([1000, 56, 124], 2)}
        for r in routes:
            self.assertEqual((r["stand"], r["facing"]), stands[r["to_site"]])
            if r["origin"] in stands:
                self.assertEqual((r["start"], r["facing_start"]), stands[r["origin"]])
            else:
                self.assertIsNone(r["facing_start"])
            self.assertEqual(sum(r["segment_steps"]), r["steps"])
            self.assertEqual(sum(r["segment_cardinal"]), r["cardinal_steps"])
        self.assertEqual(len({r["walk_sha256"] for r in routes}), 4)
        self.assertFalse(any(self.data["limits"].values()))

    def test_reverse_triggers_require_walking_and_field_arrivals_are_offset(self):
        legs = self.data["segments"]
        self.assertEqual(len(legs), 10)
        for i, reverse in ((0, 4053), (2, 4183)):
            landing = legs[i]["landing"]
            self.assertEqual(landing, list(self.sources[2][reverse].source))
            self.assertEqual(landing, legs[i+1]["start"])
            self.assertNotEqual(landing, legs[i+1]["end"])
        for i, j in ((4, 8), (5, 7)):
            self.assertNotEqual(legs[i]["landing"], legs[j]["end"])
            self.assertNotEqual(legs[i]["end"], legs[j]["landing"])
        for i in (4, 5, 7, 8):
            self.assertEqual(legs[i]["landing"], legs[i+1]["start"])
            self.assertNotIn(tuple(legs[i]["landing"]), self.sources[1])

    def test_wrong_facing_or_correct_station_with_other_script(self):
        rows, *rest = self.sources
        for n in (21, 22):
            key = paths.EVENT, n-21
            for field, replacement in ((10, 0), (15, rows[paths.EVENT, 22-n][15])):
                changed = dict(rows)
                changed[key] = deepcopy(rows[key])
                changed[key][field] = replacement
                with self.subTest(n=n, field=field), self.assertRaises(ValueError):
                    paths._plans(changed, *rest)

    def test_blocked_stand_or_landing_and_missing_guard(self):
        rows, actors, edges, sites = self.sources
        for cell in ((2000, 55, 93), (1000, 56, 124), (100, 79, 614), (1000, 117, 111),
                     (100, *paths.home.GUARD)):
            changed = dict(actors)
            if cell in changed:
                del changed[cell]
            else:
                changed[cell] = [("occupied", 0)]
            with self.subTest(cell=cell), self.assertRaises(ValueError):
                paths._collect((rows, changed, edges, sites), paths.SAMPLES)

    def test_unchanged_floor_pair_with_other_landing_or_timed_transfer(self):
        rows, actors, edges, sites = self.sources
        for ref in paths.OWNERS:
            edge = edges[ref]
            for changed in (edge._replace(destination=(edge.destination[0], 1, 1)),
                            edge._replace(condition="clock")):
                with self.subTest(ref=ref, changed=changed), self.assertRaises(ValueError):
                    paths._collect((rows, actors, {**edges, ref: changed}, sites), paths.SAMPLES)

    def test_distance_digest_and_order_are_bound(self):
        samples = [list(row) for row in paths.SAMPLES]
        for i, replacement in enumerate((6, 8, "0"*64)):
            altered = deepcopy(samples)
            altered[0][i] = replacement
            with self.subTest(field=i), self.assertRaises(ValueError):
                paths._collect(self.sources, altered)
        for changed in (samples[:-1], samples[::-1], samples[2:4] + samples[:2] + samples[4:]):
            with self.assertRaises(ValueError):
                paths._collect(self.sources, changed)

    def test_private_check_cannot_fall_back_to_public_distance(self):
        with patch.object(paths, "checked", side_effect=ValueError("missing footprint")), \
                self.assertRaisesRegex(ValueError, "missing footprint"):
            paths.report(".")


if __name__ == "__main__":
    unittest.main()
