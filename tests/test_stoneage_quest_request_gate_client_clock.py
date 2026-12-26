from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_client_clock as clock


class ClientClockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = clock.report()

    def test_distinct_codes_common_units(self):
        self.assertEqual(self.doc["seconds"], 10800)
        self.assertEqual(self.doc["units"], 1024)
        self.assertEqual(self.doc["per_phase"], [1550, 528, 2109, 1213])
        self.assertEqual({(c, s) for _, _, c, s in self.doc["phases"]}, {(0, 2), (1, 3), (2, 0), (3, 1)})
        self.assertEqual(len(set(clock.CLIENTS.values())), 2)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_edges_and_day_wrap(self):
        readings = {r[0]: r[3:] for r in self.doc["boundaries"]}
        self.assertEqual(readings, {0: [1022, 0], 1068: [200, 0], 1069: [201, 1], 1596: [300, 1],
                                    1597: [301, 2], 3705: [700, 2], 3706: [701, 3],
                                    4918: [930, 3], 4919: [931, 0], 5399: [1022, 0]})
        self.assertEqual(clock._time(clock.clock.START+9)[2:], [0, 0])
        self.assertEqual(clock._time(clock.clock.START+8)[2:], [1023, 0])

    def test_same_result_after_unsigned_timer_wrap(self):
        samples = self.doc["timer_samples"]
        self.assertEqual(len(samples), 18)
        for a, b in zip(samples[:9], samples[9:], strict=True):
            self.assertEqual(a[1:], b[1:])
            self.assertEqual(a[2:], clock._time(clock.clock.START+a[1]//1000))
        self.assertGreater(samples[11][0]+samples[11][1], clock.MASK)

    def test_invalid_unit_or_reference(self):
        for bad in (False, 0.0, -1, 1024):
            with self.assertRaises(ValueError):
                clock._phase(bad)
        with patch.object(clock, "PHASES", clock.PHASES[:-1]), self.assertRaises(ValueError):
            clock.report()

    def test_missing_source_has_no_public_fallback(self):
        with TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            clock.report(Path(tmp))


if __name__ == "__main__":
    unittest.main()
