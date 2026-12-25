"""Public floor witnesses do not imply walkability, admission, or a paid trip."""
from itertools import product
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_access as access
from tools.stoneage_quest_request_probe import RequestProbe, Start


class RequestAccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = access.access_report()
        cls.legs = {(r["start"], r["goal"]): r for r in cls.report["legs"]}

    def test_profile_and_limits(self):
        self.assertEqual(json.loads(json.dumps(self.report)), self.report)
        self.assertEqual(self.report["summary"], dict(
            ordinary_edges=2814, conditional_references=9, scenarios=18, unique_legs=18,
            states=dict(ordinary=8, conditional=5, unresolved=4, same_floor=1), all_ordinary=0))
        self.assertFalse(any(self.report["limits"].values()))

    def test_two_origins_need_the_paid_direction(self):
        # Only the Python state initializer. No executable, callbacks or player files.
        fixture = RequestProbe.__new__(RequestProbe)
        fixture.start(Start())
        self.assertEqual(self.report["callback_stone"], fixture.gold)
        for name, origin in (("from23", 31103), ("from24", 31003)):
            route, = [s for s in self.report["scenarios"] if s["name"] == name]
            self.assertEqual(route["floors"], [origin, 20401, 20404, 20406, 20406, 20401])
            leg = self.legs[origin, 20401]
            self.assertEqual(leg["status"], "conditional")
            self.assertEqual(leg["conditions"], ["fee_300"])
            self.assertEqual(leg["floors"][-5:], [31301, 40, 31501, 200, 20401])
            self.assertEqual(leg["references"][-3], "genout/wpm_40_12_18")
            self.assertEqual((fixture.gold, leg["fee_shortfall"]), (99, 201))

    def test_seven_and_eight_directional_witnesses(self):
        self.assertEqual(self.legs[20401, 20404]["references"], [1826, 1830, 1834])
        self.assertEqual(self.legs[20404, 20406]["references"], [1836, 1838])
        self.assertEqual(self.legs[20406, 20401]["references"], [1839, 1837, 1835, 1831, 1827])
        self.assertEqual(self.legs[20406, 20406]["status"], "same_floor")
        self.assertEqual(self.legs[20406, 20406]["references"], [])

    def test_both_orders_keep_all_delivery_choices(self):
        for name in ("interlock_first", "relay_first"):
            routes = [s for s in self.report["scenarios"] if s["name"] == name]
            self.assertEqual(len(routes), 8)
            self.assertEqual({tuple(f for f in s["floors"] if f in (41, 42)) for s in routes},
                             set(product((41, 42), repeat=3)))
            for route in routes:
                self.assertEqual(route["floors"][:2], [2000, 6000 if name == "relay_first" else 11215])
                self.assertEqual(route["states"].count("unresolved"), 2)
                self.assertEqual(route["states"].count("conditional"), 4)

    def test_clock_references_are_outbound_only(self):
        self.assertEqual(self.legs[2000, 6000]["floors"], [2000, 100, 31401, 40, 6000])
        for floor, gate in ((41, 2786), (42, 2843)):
            self.assertEqual(self.legs[6000, floor]["references"], [1313, gate])
            self.assertEqual(self.legs[6000, floor]["conditions"], ["clock"])
            self.assertEqual(self.legs[floor, 6000]["status"], "ordinary")

    def test_no_reverse_from_11215_or_level_assumption(self):
        self.assertEqual(self.legs[100, 11107]["conditions"], ["level_unverified"])
        for origin in (41, 42, 2000, 11107):
            self.assertEqual(self.legs[origin, 11215]["status"], "unresolved")
            self.assertEqual(self.legs[origin, 11215]["floors"], [])
        for destination in (100, 6000):
            self.assertEqual(self.legs[11215, destination]["status"], "ordinary")

    def test_shorter_conditional_reference_does_not_displace_ordinary_path(self):
        first = access.Edge(1, (1, 1, 1), (2, 2, 2))
        second = access.Edge(2, (2, 3, 3), (3, 4, 4))
        shortcut = access.Edge(3, first.source, second.destination, "clock")
        route = access._leg(access._graph([first, second]), access._graph([shortcut]), 1, 3)
        self.assertEqual(route["references"], [1, 2])

    def test_reject_unpinned_evidence(self):
        with patch.object(access, "WARP_PIN", "0" * 40), self.assertRaisesRegex(ValueError, "placement evidence"):
            access._references([])
        with self.assertRaises(ValueError):
            access._text(access.GEOMETRY_REPORT_REF, "0" * 40)


if __name__ == "__main__":
    unittest.main()
