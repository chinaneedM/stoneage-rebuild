import unittest
from collections import Counter
from unittest.mock import patch

from tools import stoneage_quest_request_gate_transit as transit
from tools import stoneage_quest_request_gate_reverse as reverse
from tools import stoneage_quest_request_two_crossing as crossing
from tools import stoneage_quest_request_timed_crossing as timed


class TransitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = transit.report()
        cls.cases = {(r["ref"], r["mode"]): r for r in cls.data["rows"]}
        cls.normal = {n: r for (n, mode), r in cls.cases.items() if mode == "normal"}

    def test_all_event_requests_are_conditional(self):
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(len(self.cases), 58)
        self.assertEqual(Counter(r["birth"] for r in self.normal.values()), {3: 25, 4: 21})
        for row in transit.handler.report()["rows"]:
            sample = self.normal[row["ref"]]
            self.assertEqual((sample["start"], sample["target"]), (row["source"], row["target"]))
            self.assertEqual(sample["forward"], [1, 1, 1, row["target"], [0], [1, 2] if row["opposite"] else [2], 1])

    def test_independent_second_event_only(self):
        returns = {r["opposite"]: r for r in reverse.report()["rows"]}
        self.assertEqual({k: v["ref"] for k, v in returns.items()}, transit.handler.BACK)
        for k, row in self.normal.items():
            if k not in returns:
                self.assertIsNone(row["reverse"])
                continue
            paired = returns[k]
            self.assertEqual(paired["category"], 3)
            self.assertEqual(row["forward"][3], paired["source"])
            self.assertEqual(row["reverse"], [1, 1, 1, paired["target"], [1], [0, 2], 1])

    def test_two_failures_cannot_be_detected_by_event_return(self):
        for ref in (1086, 4256, 4270, 4302, 4304, 4309):
            no_map, no_actor = (self.cases[ref, label] for label in ("no_map", "no_actor"))
            markers = [] if ref == 1086 else [1]
            self.assertEqual(no_map["forward"], [1, None, None, no_map["start"], [0, 2], markers, 1])
            self.assertEqual(no_actor["forward"], [1, 1, 0, no_actor["target"], [0], markers, 1])
            self.assertIsNone(no_map["reverse"])
            self.assertIsNone(no_actor["reverse"])

    def test_no_1086_dependency_in_the_six_current_approaches(self):
        routes = crossing.report()["routes"]
        self.assertEqual(len(routes), 6)
        for r in routes:
            self.assertNotIn(1086, r["placements"])
            first, *rest = r["placements"]
            self.assertEqual(first, {3: 4257, 4: 4303}[r["birth"]])
            self.assertEqual(r["requires_clock"], r["kind"] == "timed")
            if r["kind"] == "timed":
                self.assertEqual(rest, [{3: 4270, 4: 4309}[r["birth"]]])
        back = timed.report()["return_paths"]
        self.assertEqual([r["refs"] for r in back], [[4271, 4256], [4272, 4256], [4310, 4302], [4311, 4302]])
        self.assertEqual({r["refs"][0] for r in back} - set(transit.handler.BACK.values()), {4272, 4311})

    def test_changed_occupancy_or_wrong_second_event_rejected(self):
        for key in ("missing_marker", "extra_event", "wrong_cell"):
            changed = transit._expected(transit.chart._sources())
            case = next(r for r in changed if r["ref"] == 4256 and r["mode"] == "normal")
            if key == "missing_marker":
                case["forward"][5] = [2]
            elif key == "extra_event":
                case["forward"][-1] = 2
            else:
                case["reverse"][3] = case["target"]
            with patch.object(transit, "_measure", return_value=changed), self.assertRaises(ValueError):
                transit.report("unused")

    def test_evidence_cannot_be_promoted(self):
        earlier = transit.handler.report()
        earlier["limits"]["actor_moved"] = True
        with patch.object(transit.handler, "report", return_value=earlier), self.assertRaises(ValueError):
            transit.report()


if __name__ == "__main__":
    unittest.main()
