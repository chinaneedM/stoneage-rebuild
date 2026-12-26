from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_time_join as join


class GateTimeJoinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = join.window.report()
        cls.movement = join.phase.report()
        cls.positions, cls.events = join._bind(cls.client, cls.movement)
        cls.traces = join._reference(cls.positions)
        with patch.object(join.window, "report", return_value=cls.client), \
                patch.object(join.phase, "report", return_value=cls.movement):
            cls.doc = join.report()
        cls.rows = {r["ref"]: r for r in cls.doc["rows"]}

    def test_four_separate_arguments_every_second(self):
        self.assertEqual(list(self.rows), [4267, 4270, 4306, 4309])
        self.assertEqual([self.doc[k] for k in ("seconds_per_site", "mode_zero_calls", "mode_one_calls",
                                               "controlled_field")], [5400, 21600, 21600, 76])
        for ref, r in self.rows.items():
            expected = (1, 6) if ref in (4267, 4306) else (2, 7)
            self.assertEqual((r["mode_zero"], r["code"]), expected)
            self.assertEqual(len(self.traces[ref]), 5400)
            self.assertTrue(all(k == expected[0] and v in (-1, k) for k, v in self.traces[ref]))

    def test_exact_difference_is_the_other_client_phase(self):
        for ref in (4270, 4309):
            r = self.rows[ref]
            self.assertEqual((r["seconds"], r["helper_seconds"], r["client_only"], r["helper_only"]),
                             (2078, 1550, 528, 0))
            self.assertEqual(r["client_only_offsets"], [[1069, 1596]])
            self.assertEqual(r["client_only_units"], [[201, 300]])
            self.assertEqual([p[:6] for p in r["samples"][1:5]], [
                [1068, 200, 0, 2, 1, 2], [1069, 201, 1, 3, 1, -1],
                [1596, 300, 1, 3, 1, -1], [1597, 301, 2, 0, 0, -1]])
            self.assertTrue(all(v == (2, -1) for v in self.traces[ref][1069:1597]))

    def test_morning_markers_have_no_difference(self):
        for ref in (4267, 4306):
            r = self.rows[ref]
            self.assertEqual((r["seconds"], r["helper_seconds"], r["client_only"], r["helper_only"]),
                             (1213, 1213, 0, 0))
            self.assertEqual(r["client_only_units"], [])
            self.assertEqual([p[:4] for p in r["samples"] if p[4]], [[3706, 701, 3, 1], [4918, 930, 3, 1]])

    def test_supplied_events_are_independent_of_both_clock_checks(self):
        self.assertEqual(self.doc["samples"], dict(both=12, client_only=4, helper_only=0, neither=24))
        for r in self.rows.values():
            self.assertEqual([p[0] for p in r["samples"]], self.client["offsets"])
            self.assertTrue(all(p[-3:] == [1, 1, 1] for p in r["samples"]))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_reject_wrong_coordinate_clock_or_occupancy(self):
        client = deepcopy(self.client)
        next(r for r in client["rows"] if r["ref"] == 4270)["source"][2] += 1
        with self.assertRaisesRegex(ValueError, "source"):
            join._bind(client, self.movement)
        for key, value in (("target", [3011, 0, 0]), ("arrival_lists", [[0], [1]]), ("marker_class", 7)):
            changed = deepcopy(self.movement)
            next(r for r in changed["cells"] if r["ref"] == 4267)[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "event receipts"):
                join._bind(self.client, changed)
        changed = deepcopy(self.movement)
        changed["phases"][2] = 2
        with self.assertRaises(ValueError):
            join._bind(self.client, changed)

    def test_trace_and_boundary_mismatch_cannot_be_silently_accepted(self):
        changed = deepcopy(self.traces)
        changed[4270][1069] = (2, 2)
        with self.assertRaisesRegex(ValueError, "helper traces"):
            join._collect(self.positions, self.events, changed)
        fixed = deepcopy(self.positions)
        fixed[1]["sampled"][2] = 0
        with self.assertRaisesRegex(ValueError, "sampled client"):
            join._collect(fixed, self.events, self.traces)

    def test_missing_helper_source_does_not_use_the_reference(self):
        with TemporaryDirectory() as tmp, patch.object(join.window, "report", return_value=self.client), \
                patch.object(join.phase, "report", return_value=self.movement), self.assertRaisesRegex(ValueError, "missing"):
            join.report(tmp)


if __name__ == "__main__":
    unittest.main()
