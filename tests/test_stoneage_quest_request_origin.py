from copy import deepcopy
import unittest

from tools import stoneage_quest_request_origin as origin


class OriginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = origin._package({str(n): origin._scenario(n) for n in origin.PATHS})

    def test_parameter_sites_and_different_quantity_forms(self):
        scope = origin.source_scope()
        self.assertEqual([r[:-1] for r in scope["sites"]], [
            [23, "giiru/event/garunaev2", ["giiru/event/garunaev1.create", 1], 31103, 16, 8],
            [24, "giiru/event/garunaev5", ["giiru/event/garunaev1.create", 4], 31003, 16, 8]])
        self.assertEqual(len(scope["sections"]), 12)
        for n, quantity in ((23, 1), (24, None)):
            entry, = [r for r in scope["sections"] if r[:2] == [n, 3]]
            self.assertEqual(entry[2:], ["REQUEST", n, [[["ENDEV", "!=", 47-n, None, None],
                                                        ["LV", ">", 30, None, None]]], 2414, quantity])
        self.assertEqual(scope["item_sha256"], "4618977dbec344a77f7a307dc996d2f1774bef4967b0c345910d5f0fd498eb96")

    def test_empty_start_keeps_origin_active_through_both_transfers(self):
        self.assertEqual(origin.ENTRY.ids, ())
        self.assertFalse(any(self.data["limits"].values()))
        for n in origin.PATHS:
            route = self.data["results"][str(n)]["route"]
            self.assertEqual([r["post"][1] for r in route], [[n], [7, n], [7, n], [n], [8, n], [n]])
            self.assertEqual([r["post"][2] for r in route], [[], [], [], [7], [7], [7, 8]])
            self.assertEqual([r["requested"] for r in route], [[2414], [2425], [2424], [], [2426], [1206]])
            self.assertTrue(all(r["post"][3:] == [31, 20] and r["decline"] for r in route))
            self.assertEqual(route[-1]["post"][0], [[5, 2414], [6, 1206]])

    def test_entry_boundary_priority_and_failed_grants(self):
        for r in self.data["results"].values():
            controls = r["controls"]
            self.assertEqual(controls["level-30"]["stop"], "_rand")
            self.assertEqual(controls["level-32"]["inserted"], [5])
            self.assertEqual(controls["other-active"]["selected"][0], [2, 1])
            self.assertEqual(controls["other-done"]["selected"][0], [5, 2])
            self.assertEqual(controls["self-done"]["selected"][0], [5, 1])
            self.assertEqual(controls["last"]["inserted"], [19])
            self.assertEqual(controls["arrives"]["inserted"], [6])
            for tag in ("fills", "full", "absent-25", "absent-26", "held-25", "held-26"):
                self.assertFalse(controls[tag]["changes"])
            for failed, retry in r["failures"].values():
                self.assertEqual(failed["post"], [[], [], [], 31, 20])
                self.assertEqual(retry["post"], r["route"][0]["post"])

    def test_reopen_preserves_physical_slot_and_does_not_normalize_deletion(self):
        for n, removed in ((23, []), (24, [5])):
            row = self.data["results"][str(n)]
            opposite, keep, cancel, retake = row["reopen"]
            self.assertEqual(opposite["post"], row["route"][-1]["post"])
            self.assertEqual(keep["post"], opposite["post"])
            self.assertEqual(cancel["cleared"], removed)
            self.assertEqual(cancel["post"][1:], [[], [7, 8], 31, 19])
            self.assertIn([6, 1206], cancel["post"][0])
            self.assertEqual(retake["inserted"], [7] if n == 23 else [5])
            self.assertEqual(row["controls"]["double"]["cleared"], [] if n == 23 else [5, 6])

    def test_message_is_limited_to_active_low_level_missing_input(self):
        for n in origin.PATHS:
            first, again = self.data["results"][str(n)]["message"]
            self.assertEqual(first["changes"], [[0, [["create"], ["insert"], ["take", n]]]])
            self.assertEqual(first["post"], [[[5, 2414]], [n], [], 30, 20])
            self.assertEqual(again["post"], first["post"])
            self.assertFalse(again["changes"])

    def test_public_projection_matches_measured_digest_and_rejects_lost_origin(self):
        self.assertEqual(origin.digest(self.data), "930b5d3223d78fe4388991ef74d92fa760eb69d0ce53539c91b138166e1be44e")
        self.assertEqual(origin.verify_private(self.data), dict(
            chains=2, steps=12, declines=12, controls=36, reopens=8, failure_retry_pairs=4,
            immediate_message_grants=2, message_reopens=2, retained_after_cancel=[23]))
        bad = deepcopy(self.data)
        bad["results"]["23"]["route"][1]["post"][1] = [7]
        with self.assertRaisesRegex(ValueError, "origin observation"):
            origin.verify_private(bad)


if __name__ == "__main__":
    unittest.main()
