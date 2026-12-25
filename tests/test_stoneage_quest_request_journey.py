"""Cross-check four geometric joins, fee state and the public receipt."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_journey as journey


class JourneyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = journey.load_report()
        cls.sources = [m.source_scope() for m in (journey.ingress, journey.approach,
                                                   journey.timed, journey.postfare)]
        cls.sources.append(journey.walk.load_report())

    def test_four_joins(self):
        rows = journey.verify(self.report)
        self.assertEqual([(r["origin"], r["exit"], r["steps"], r["cardinal_steps"]) for r in rows],
                         [(23, 1822, 1670, 2160), (23, 1824, 1668, 2158),
                          (24, 1822, 1613, 2058), (24, 1824, 1611, 2056)])
        for r in rows:
            self.assertEqual(r["price"], 300)
            self.assertEqual(r["local_save_fixture"], r["exit"] == 1822)
        self.assertEqual(self.report["summary"]["callbacks"], 96)
        self.assertFalse(any(self.report["limits"].values()))

    def test_only_controlled_balances(self):
        trials = self.report["balances"]["trials"]
        self.assertEqual({(r["origin"], r["before"]) for r in trials},
                         {(23, 300), (24, 300), (23, 301), (24, 301)})
        for r in trials:
            self.assertEqual(r["balances"], [r["before"]] + [r["before"] - 300] * 5)
            self.assertEqual(r["terminal"], [[[5, 2414], [6, 1206]], [r["origin"]], [7, 8], 31, 20])
        for insufficient in (99, 299):
            fake = deepcopy(self.report["balances"])
            fake["trials"][0]["before"] = insufficient
            with self.assertRaises(ValueError):
                journey.collect(fake)

    def test_forged_station(self):
        a = deepcopy(self.sources)
        site, = [r for r in a[1]["approaches"] if r["ingress"] == 2183]
        site["stand"] = [40, 13, 18]
        site["east_usable"] = True
        with self.assertRaisesRegex(ValueError, "fare station"):
            journey._itineraries(*a)

    def test_same_floor_is_insufficient(self):
        a = deepcopy(self.sources)
        a[0]["origins"]["24"]["landing"][1] += 1
        with self.assertRaisesRegex(ValueError, "arrival"):
            journey._itineraries(*a)
        a = deepcopy(self.sources)
        a[3]["segments"][0]["start"][2] += 1
        with self.assertRaisesRegex(ValueError, "destination"):
            journey._itineraries(*a)

    def test_alternate_and_cardinal_not_interchangeable(self):
        for which in ("secondary", "axis_primary"):
            a = deepcopy(self.sources)
            a[4]["observation"]["paths"][which][0]["start"][2] += 1
            with self.assertRaisesRegex(ValueError, "transfer landing"):
                journey._itineraries(*a)

    def test_reject_promotion(self):
        fake = deepcopy(self.report)
        fake["limits"]["native_payment"] = True
        with self.assertRaisesRegex(ValueError, "drift"):
            journey.verify(fake)
