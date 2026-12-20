from unittest import TestCase
from tools.stoneage_map_world_gate_prerequisites import arrivals, distances, ORIGINS


class PrerequisiteTests(TestCase):
    def setUp(self):
        rows = [dict(status="REACHED", target_floor=f, destination=[f, x, y],
                     independent_replay_verified=True, independent_disk_reopen_verified=True,
                     payload_verified=True, destination_save=f"key-{f}") for f, x, y in sorted(ORIGINS)]
        self.data = dict(attempts=rows[:2], airplane_5100_expansion=dict(attempts=rows[2:]))

    def test_origins_cannot_cross_scopes(self):
        self.assertEqual(arrivals(self.data)[5106][2], "transport_reference")
        row = self.data["airplane_5100_expansion"]["attempts"].pop()
        self.data["attempts"].append(row)
        with self.assertRaises(ValueError):
            arrivals(self.data)

    def test_only_fully_verified_origins(self):
        for field in ("independent_replay_verified", "independent_disk_reopen_verified", "payload_verified"):
            row = self.data["attempts"][0]
            row[field] = False
            with self.assertRaises(ValueError):
                arrivals(self.data)
            row[field] = True

    def test_portal_landing_can_leave_but_cannot_pass_next_portal(self):
        stops = {(0, 0), (2, 0)}
        self.assertEqual(distances(5, 1, (0, 0), stops, set(), lambda a, b: True),
                         {(0, 0): 0, (1, 0): 1, (2, 0): 2})

    def test_one_way_and_occupied(self):
        right = lambda a, b: a[0] < b[0]
        self.assertEqual(len(distances(4, 1, (0, 0), set(), set(), right)), 4)
        self.assertEqual(len(distances(4, 1, (3, 0), set(), set(), right)), 1)
        self.assertEqual(len(distances(4, 1, (0, 0), set(), {(2, 0)}, right)), 2)
