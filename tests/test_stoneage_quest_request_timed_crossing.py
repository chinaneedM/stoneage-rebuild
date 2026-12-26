import unittest
from copy import deepcopy
from unittest.mock import patch

from tools import stoneage_quest_request_timed_crossing as timed


class TimedCrossingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.near = timed.crossing.report()
        cls.far = timed.local.report()
        cls.sources = timed.crossing._sources()
        cls.local = timed.local._sources()
        cls.plans = timed._plans(cls.sources, cls.local)
        cls.table = timed._table(cls.sources[0])
        cls.data = timed.report()

    def test_event_class_is_separate_from_clock(self):
        self.assertEqual(self.data["source_counts"], {"NULL": 12, "M": 7, "N": 2, "A": 5})
        self.assertEqual(self.data["object_codes"], {"NULL": 3, "A": 7, "N": 8, "M": 6})
        self.assertEqual([(r["ref"], r["line"], r["code"]) for r in self.data["room_entries"]],
                         [(4270, 643, 7), (4309, 682, 7)])
        helper = self.data["separate_clock_helper"]
        self.assertEqual((helper["phase"], helper["seconds"], helper["period"]), (2, 1550, 5400))
        self.assertFalse(any(self.data["limits"].values()))

    def test_no_service_chosen_by_initialization(self):
        for room, stand, n, direction in zip(self.data["room_sites"], ([3014, 16, 17], [4014, 18, 16]),
                                              (27, 33), (4, 7), strict=True):
            self.assertEqual((room["stand"], room["steps"], room["npc_facing"]), (stand, n, direction))
            self.assertEqual(room["adjacent_free_directions"], [4, 5, 6])
            self.assertEqual(room["target_checks"], [1, 0])
            self.assertEqual(room["accepted_if_target_valid"], [1, 1])
            self.assertEqual(room["accepted_if_target_invalid"], [0, 1])
            self.assertIsNone(room["selected"])

    def test_independent_returns_and_detached_arrival(self):
        self.assertEqual([(r["refs"], r["steps"], r["cardinal_steps"]) for r in self.data["return_paths"]],
                         [([4271, 4256], 27, 34), ([4272, 4256], 27, 35),
                          ([4310, 4302], 33, 38), ([4311, 4302], 33, 39)])
        walks = self.data["detached_walks"]
        self.assertTrue(all(r["start"] == [2000, 65, 58] for r in walks))
        self.assertEqual([(r["site"], r["refs"], r["steps"], r["cardinal_steps"]) for r in walks],
                         [(21, [], 38, 45), (22, [870, 856], 720, 912)])

    def test_table_rejects_extra_marker_duplicate_source_and_wrong_coordinates(self):
        # Numeric fixtures only. The private reader also pins the complete table.
        lines = [[b"NONE", b"NULL", b"x", b"x", b"NULL"] for _ in range(2981)]
        for n, code, edge, *_ in self.table:
            lines[n-1][1:4] = [code.encode(), *[",".join(map(str, point)).encode()
                                                for point in (edge.source, edge.destination)]]
        timed._rows(lines, self.table)
        for n, field, value in ((1, 1, b"A"), (643, 1, b"N"), (682, 1, b"NULL"),
                                (2, 2, lines[642][2]), (644, 3, b"0,0,0")):
            changed = lines.copy()
            changed[n-1] = lines[n-1].copy()
            changed[n-1][field] = value
            with self.subTest(line=n), self.assertRaises(ValueError):
                timed._rows(changed, self.table)

    def test_return_conditions_active_occupancy_and_service_order(self):
        rows, actors, edges, facts = self.sources
        for ref, change in ((4272, dict(condition="clock")), (4310, dict(destination=(4000, 56, 94))),
                            (4309, dict(condition=None))):
            altered = {**edges, ref: edges[ref]._replace(**change)}
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                timed._plans((rows, actors, altered, facts), self.local)
        for p in ((3014, 16, 16), (4014, 19, 16)):
            with self.subTest(site=p), self.assertRaises(ValueError):
                timed._plans((rows, {**actors, p: actors[p][::-1]}, edges, facts), self.local)
        a, visitors, c, d = self.local
        with self.assertRaises(ValueError):
            timed._plans(self.sources, (a, {**visitors, timed.LANDING: [1]}, c, d))

    def test_missing_source_changed_walk_or_misjoined_arrival(self):
        with patch.object(timed, "checked", side_effect=ValueError("missing")), self.assertRaisesRegex(
                ValueError, "missing"):
            timed.report(".")
        with self.assertRaises(ValueError):
            timed._collect(self.table, self.plans, timed.SAMPLES[:-1], self.near, self.far)
        changed = deepcopy(self.far)
        changed["routes"][2]["segment_steps"][1] -= 1
        with self.assertRaises(ValueError):
            timed._collect(self.table, self.plans, timed.SAMPLES, self.near, changed)
