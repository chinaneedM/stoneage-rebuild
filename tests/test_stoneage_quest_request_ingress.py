"""Public checks on upstream anchors, directed passages and pinned walks."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_ingress as ingress


class IngressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = ingress.source_scope()

    def test_origins_and_conditions(self):
        self.assertEqual(set(self.result["origins"]), {"23", "24"})
        for n, floor, steps, cardinal in (("23", 31103, 423, 539), ("24", 31003, 366, 437)):
            row = self.result["origins"][n]
            self.assertEqual(row["site"], [floor, 16, 8])
            self.assertEqual((row["start"], row["facing"]), ([floor, 17, 8], 6))
            self.assertEqual((row["steps"], row["cardinal_steps"]), (steps, cardinal))
            self.assertEqual(sum(row["segment_steps"]), steps)
            self.assertEqual(row["landing"], [40, 12, 1])
        self.assertFalse(any(self.result["limits"].values()))

    def test_directed_passages(self):
        for n, start in (("23", [2052, 2050, 2046]), ("24", [2042, 2040, 2036])):
            row = self.result["origins"][n]
            self.assertEqual(row["placements"], start + [3863, 2144, 2183])
            self.assertEqual([s["placement"] for s in row["segments"]], row["placements"])
            last = row["start"]
            for s in row["segments"]:
                self.assertEqual(s["start"], last)
                self.assertEqual(s["trigger"][0], last[0])
                last = s["landing"]
            self.assertEqual(last, row["landing"])

    def test_independent_server_maps(self):
        a, b = [row for row in ingress.MAPS if row[1] == 31001]
        self.assertEqual(self.result["server_31001_samples"], 2)
        self.assertNotEqual(a[0], b[0])
        self.assertNotEqual(a[4], b[4])
        self.assertEqual(a[1:4], b[1:4])

    def test_redirected_landing(self):
        with patch.object(ingress, "LANDING", (40, 12, 2)):
            with self.assertRaisesRegex(ValueError, "anchor"):
                ingress.source_scope()

    def test_same_total_tamper(self):
        fake = deepcopy(ingress.SAMPLES)
        fake["24"]["steps"][1] += 1
        fake["24"]["steps"][2] -= 1
        with self.assertRaisesRegex(ValueError, "measurements"):
            ingress._collect(fake)
