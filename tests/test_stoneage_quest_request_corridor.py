"""Separate arrival references from ordinary movement and task callbacks."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_corridor as c


class CorridorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = c.load_report()
        cls.summary = c.verify(cls.report)
        cls.terrain = cls.report["observation"]["terrain"]

    def test_callback_success_does_not_waive_entrance_requirements(self):
        self.assertEqual(self.summary["callbacks"]["steps"], 44)
        self.assertEqual(self.summary["callbacks"]["other_differences"], 0)
        self.assertEqual(self.summary["terrain"]["grid_cases"], 32)
        self.assertFalse(any(self.report["limits"].values()))
        cases = c.conditions.source_scope()["cases"]
        for row in cases:
            self.assertEqual(row["free_match"][0], row["level"] == 70 and row["end4"])
            self.assertEqual(row["free_match"][1], row["level"] == 70)

    def test_ordinary_reachability_boundaries(self):
        trials = self.terrain["trials"]
        blocked = trials["occupied"]
        self.assertFalse(any(s["reached"] for s in blocked.values()))
        self.assertEqual(blocked["inbound"]["cells"], 11983)
        self.assertEqual(blocked["return"]["cells"], 5332)
        for side, position, distance, back in (("west_empty", c.WEST, 1299, 780),
                                                ("east_empty", c.EAST, 1323, 804)):
            branch = trials[side]
            self.assertEqual(branch["inbound"]["steps"], distance)
            self.assertEqual(branch["return"]["steps"], back)
            for key in ("inbound", "return", "axis_in", "axis_back"):
                self.assertEqual(branch[key]["crossed"], [list(position)])
            self.assertGreater(branch["axis_back"]["steps"], back)
            self.assertGreater(branch["axis_in"]["steps"], distance)
        self.assertFalse(any(v["north"]["reached"] for v in trials.values()))
        self.assertEqual(trials["both_empty"]["inbound"], trials["west_empty"]["inbound"])

    def test_no_ordinary_gate_inferred_from_exit(self):
        warps, _ = c._geometry()
        self.assertFalse(any(dest[0] == 11215 for _, dest in warps.values()))
        controls = self.terrain["controls"]
        self.assertFalse(controls["no_11215"]["reached"])
        self.assertEqual(controls["after_gate"]["steps"], 5)
        self.assertEqual(controls["after_service"]["steps"], 1)
        self.assertEqual(controls["north_to_south"]["placements"], [2426])
        self.assertEqual([r["last_warp"] for r in self.terrain["exits"]], [2420, 2421, 2422, 2373, 2374, 2375])
        for r in self.terrain["exits"]:
            self.assertEqual(r["destination_inside_sample"], r["target"][0] == 11214)

    def test_changed_occupants_and_unmeasured_warps_fail(self):
        for case in ("blocked", "count", "swap", "wrong_direction", "extra", "reverse"):
            data = deepcopy(self.terrain)
            route = data["trials"]["east_empty"]["inbound"]
            if case == "blocked":
                data["trials"]["occupied"]["inbound"] = route
            elif case == "count":
                route["steps"] = 1322
            elif case == "swap":
                route["crossed"] = [list(c.WEST)]
            elif case == "wrong_direction":
                route["placements"][0] = 2377
            elif case == "extra":
                data["controls"]["new"] = route
            else:
                data["exits"][0]["target"] = list(c.ARRIVAL)
            with self.subTest(case=case), self.assertRaises(ValueError):
                c._inspect(data)

    def test_changed_trace_or_authority_fails(self):
        for field in ("digest", "authority"):
            value = deepcopy(self.report)
            if field == "digest":
                value["observation"]["terrain"]["controls"]["approach_east"]["digest"] = "0" * 64
            else:
                value["limits"]["battle"] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                c.verify(value)
