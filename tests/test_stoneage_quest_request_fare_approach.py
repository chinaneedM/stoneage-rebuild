"""Client fallback checks never resolve the server-map conflict."""
import json
import unittest

from tools import stoneage_quest_request_fare_approach as approach
from tools.stoneage_client_hitmap_core import ClientHitMap


class FareApproachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = approach.source_scope()

    def test_blocked_east_replaced_by_north_stand(self):
        row, _ = self.report["approaches"]
        self.assertEqual((row["ingress"], row["start"], row["site"]), (2183, [40, 12, 1], [40, 12, 18]))
        self.assertEqual((row["east"], row["east_usable"]), ([40, 13, 18], False))
        self.assertEqual((row["stand"], row["facing"], row["offset"]), ([40, 12, 17], 4, [0, 1]))
        self.assertEqual((row["steps"], row["cardinal_steps"]), (16, 22))

    def test_second_paid_site_reachable_from_warp_landing(self):
        _, row = self.report["approaches"]
        self.assertEqual((row["ingress"], row["start"], row["site"]), (2187, [40, 6, 3], [40, 1, 8]))
        self.assertEqual((row["east"], row["east_usable"]), ([40, 2, 8], True))
        self.assertEqual((row["stand"], row["facing"], row["offset"]), ([40, 2, 8], 6, [-1, 0]))
        self.assertEqual((row["steps"], row["cardinal_steps"]), (6, 9))

    def test_31001_is_separate_from_the_paid_routes(self):
        first, second = self.report["client_controls_31001"]
        self.assertEqual(first["start"], second["start"])
        self.assertEqual(first["start"], [31001, 7, 4])
        for row, exit_id, x, cardinal in ((first, 2036, 24, 64), (second, 2038, 25, 65)):
            self.assertEqual((row["ingress"], row["placement"]), (2040, exit_id))
            self.assertEqual(row["trigger"], [31001, x, 49])
            self.assertEqual((row["steps"], row["cardinal_steps"]), (50, cardinal))
            self.assertNotIn("stand", row)
        self.assertFalse(self.report["limits"]["server_conflict_resolved"])

    def test_public_scope_is_client_reconstruction_only(self):
        self.assertEqual(json.loads(json.dumps(self.report)), self.report)
        self.assertTrue(self.report["controlled_starts"])
        self.assertFalse(any(self.report["limits"].values()))
        evidence = self.report["evidence"]
        self.assertEqual(evidence["profile"], "RECOVERED25_DESCENDANT_STABLE_CLIENT_HITMAP_R1")
        self.assertFalse(evidence["exact_binary"])
        self.assertEqual(set(evidence["dat_sha256"]), {"40", "31001"})

    def test_synthetic_client_cell_and_npc_flanks(self):
        # A collision cell or a standing actor on the flank prevents a diagonal shortcut.
        end = (2, 2)
        for blocked in (True, False):
            values = [0] * 16
            values[6] = int(blocked)
            grid = approach._Grid(ClientHitMap(4, 4, tuple(values)), set() if blocked else {(2, 1)}, end)
            route = approach.post._find(grid, (1, 1), end, True)
            self.assertEqual(len(route), 2)
            with self.assertRaisesRegex(ValueError, "corner"):
                approach.post._replay(grid, (1, 1), end, [3], True)

    def test_drift_cannot_reinstate_old_position(self):
        observed = {**approach.SAMPLES, 2183: (True, *approach.SAMPLES[2183][1:])}
        with self.assertRaisesRegex(ValueError, "observations"):
            approach._report(approach._sources(), observed)


if __name__ == "__main__":
    unittest.main()
