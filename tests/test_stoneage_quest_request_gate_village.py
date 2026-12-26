import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_gate_village as village


class VillageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = village.report()

    def test_eight_exits_converge_on_five_markers(self):
        rows = self.doc["rows"]
        self.assertEqual(len(rows), 18)
        self.assertEqual({r: k for r, k, *_ in rows}, {
            4257: 4256, 4258: 4256, 4271: 4270, 4272: 4270,
            4303: 4302, 4305: 4304, 4310: 4309, 4311: 4309})
        self.assertEqual(len({tuple(r[2]) for r in rows}), 5)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_occupied_marker_remains_while_role_moves(self):
        seen = set()
        for ref, _, start, step in self.doc["rows"]:
            d, stop, end, left, right, calls, code, scans = step
            self.assertEqual((stop, left, right, code), ("before_encounter", [1], [2], 0))
            self.assertEqual(end, list(village.walker._point(start, d)))
            self.assertEqual(scans, [end, start])
            self.assertEqual(calls[village.walker.contact.SAME], [0, 1])
            self.assertEqual(calls[village.walker.contact.ABLE], [1]*(1 if d % 2 == 0 else 3))
            self.assertEqual(calls[village.walker.contact.MOVE], [1])
            self.assertNotIn((ref, d), seen)
            seen.add((ref, d))
        self.assertEqual(seen, {(r, d) for r, ds in village.EXITS.items() for d in ds})

    def test_six_approaches_and_four_returns_use_observed_steps(self):
        routes = self.doc["bindings"]
        self.assertEqual([k for _, k, _ in routes], [1071, 1089, 1071, None, 4270, 4309, 4256, 4256, 4302, 4302])
        self.assertEqual([i for i, _, _ in routes[6:]], [4271, 4272, 4310, 4311])
        self.assertLessEqual({(i, d) for i, _, d in routes}, {(r, step[0]) for r, _, _, step in self.doc["rows"]})
        self.assertEqual([d for r, _, d in routes if r == 4303], [0, 0, 6])

    def test_stale_role_marker_event_or_claimed_completion_rejected(self):
        for field, value in ((3, []), (4, [1, 2]), (6, 1), (1, "return")):
            data = village._expected({e.ref: (None, tag, e, k, p) for e, tag, k, p in village.rooms._sources()})
            data[0][0][3][field] = value
            with patch.object(village, "_measure", return_value=data), self.assertRaises(ValueError):
                village.report("unused")

    def test_route_drift_rejected(self):
        with patch.object(village, "BINDINGS", village.BINDINGS[:-1]), self.assertRaises(ValueError):
            village.report()


if __name__ == "__main__":
    unittest.main()
