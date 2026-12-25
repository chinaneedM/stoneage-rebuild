"""Only directed reachability with the specified frozen player state."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_funding as funding


class FundingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.floors = funding.source_scope()
        cls.rows = funding.access._load(funding.access.WARP, funding.access.WARP_PIN)

    def test_budget_bounds(self):
        self.assertEqual({k: len(v) for k, v in self.floors.items()},
                         dict(ordinary=86, timed=88, no_positive_amount=155, unfiltered_under_300=545,
                              fixed_flags_under_300=135))
        self.assertEqual(self.floors["timed"] - self.floors["ordinary"], {41, 42})
        for name in ("ordinary", "timed", "no_positive_amount", "fixed_flags_under_300"):
            self.assertTrue({110, 200, 20401}.isdisjoint(self.floors[name]))
        self.assertIn(117, self.floors["no_positive_amount"])
        self.assertNotIn(117, self.floors["fixed_flags_under_300"])
        self.assertFalse(any(self.report["limits"].values()))

    def test_do_not_auto_accept_one_unit_route(self):
        graph = self.report["graph"]
        path = graph["counterexample_only"]
        self.assertEqual(path[path.index(40) + 1], 30621)
        self.assertEqual(path[path.index(117) + 1], 110)
        self.assertEqual(path[-1], 20401)
        self.assertEqual(graph["flags"], dict(distinct_states=243, neither=238, first_only=3,
                                               second_only=2, both=0))
        links = funding._services(self.rows)
        for end, now, expected in (([], [23], []), ([], [24], []), ([4, 69, 70], [72], []),
                                   ([4, 69, 70], [71, 72], [1]), ([4, 69, 70, 71], [72], [2]),
                                   ([4, 69, 70, 71, 72], [], [2])):
            allowed = funding._filter(links, end, now)
            self.assertEqual([e.ref[1] for e in allowed if e.ref[0] == funding.EVENT], expected)
            self.assertFalse(any(e.condition == 300 for e in allowed))

    def test_three_fees_do_not_have_same_effect(self):
        costs = self.report["graph"]["positive_amounts"]
        self.assertEqual(set(costs), {"110", "31301", "31401", "31501"})
        self.assertEqual(costs["110"]["amount"], 1)
        for layer in ("31301", "31401", "31501"):
            self.assertEqual(costs[layer]["amount"], 300)
        for layer in ("110", "31301"):
            self.assertEqual(costs[layer]["goals"], [])
        for layer in ("31401", "31501"):
            self.assertEqual(costs[layer]["goals"], [200, 20401])

    def test_direction_is_not_symmetric_by_default(self):
        a = funding.access.Edge(1, (4,), (5,))
        b = funding.access.Edge(2, (5,), (6,))
        self.assertEqual(funding._reachable([a, b], 4), {4, 5, 6})
        self.assertEqual(funding._reachable([a, b], 6), {6})

    def test_zero_targets_and_missing_amounts(self):
        links = funding._services(self.rows)
        self.assertEqual(len(links), 209)
        self.assertTrue(all(l.destination[0] > 0 for l in links))
        self.assertEqual(sum(l.condition is None for l in links), 68)
        self.assertEqual(self.report["graph"]["omitted_zero_targets"], 94)

    def test_reject_tampered_condition_and_fee(self):
        for path, key, value in ((funding.EVENT, "original_FREE_decoded_cp950_utf8_sha256", "0"*64),
                                 ("genout/wpm_117_6_5", "source_misc_numeric_fields", {"MONEY": True}),
                                 ("genout/wpm_40_12_18", "source_warp_coordinate_triples", [[31501, 32, 3]])):
            doc = deepcopy(self.rows)
            row = next(s for s in doc["source_control_segments"] if s["script_path"] == path)
            row[key] = value
            with self.assertRaises(ValueError):
                funding._services(doc)

    def test_source_redirect(self):
        doc = deepcopy(self.rows)
        ref = next(r for r in doc["source_create_references"] if r["original_source_script_path"] == funding.EVENT)
        ref["floor_id"] = 41
        with self.assertRaisesRegex(ValueError, "fare origin"):
            funding._services(doc)
