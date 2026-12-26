from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_bidirectional_handoffs as audit
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_probe import Start


class BidirectionalHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(audit.branches, "sources", side_effect=AssertionError("private input")):
            cls.obs = audit.branches.load_report()["observations"]
            cls.summary = audit.summary()

    def test_four_bound_routes_share_two_inventory_transitions(self):
        self.assertEqual(audit.names(), ("field-1", "field-2", "field-4", "field-8"))
        self.assertEqual((self.summary["routes"], self.summary["steps"]), (4, 8))
        self.assertFalse(any(self.summary["limits"].values()))
        self.assertEqual(json.loads(json.dumps(self.summary)), self.summary)
        for name, first, second, given, returned in (
            ("field-1", 22, 21, 2415, 2414), ("field-2", 21, 22, 2414, 2415),
            ("field-4", 21, 22, 2414, 2415), ("field-8", 22, 21, 2415, 2414),
        ):
            with self.subTest(name=name):
                a, b = audit.route(name)
                self.assertIsInstance(a, Step)
                self.assertIsInstance(b, Step)
                self.assertEqual((a.site, b.site), (first, second))
                self.assertEqual((a.before, a.after, b.before, b.after),
                                 (Start(), Start((given,), (2,)), a.after, Start((returned,), end=(2,))))
                self.assertEqual((a.cleared, a.slots, a.grants), ((), (), ((5, given),)))
                self.assertEqual(a.post_slots, b.slots)
                self.assertEqual((b.cleared, b.grants, b.post_slots), ((5,), ((5, returned),), b.grants))
                self.assertEqual((a.commit_index, b.commit_index, a.replies, b.replies), (0, 1, (4, 1), (4, 1)))
                self.assertEqual((a.headers, b.headers), (((12, 234), (1, 231)), ((12, 235), (1, 430))))

    def test_failed_controls_are_partial_observations_only(self):
        failures = audit.failed()
        self.assertEqual(len(failures), 8)
        self.assertEqual({r[:4] for r in failures}, {
            (name, index, fault, 1) for name in ("field-1", "field-2")
            for index in (0, 1) for fault in ("factory", "insert")})
        for name, index, fault, _, bad in failures:
            good = audit.route(name)[index]
            self.assertEqual((bad.site, bad.before, bad.slots), (good.site, good.before, good.slots))
            self.assertEqual((bad.grants, bad.post_slots, bad.commit_index), ((), (), index))
            self.assertEqual((bad.cleared, bad.replies, bad.after),
                             ((5,), (4, 1), Start(end=(2,))) if index else ((), (4,), Start()))
            self.assertNotEqual(good, bad)
            with self.assertRaises(ValueError):
                audit.route(f"{name}-{fault}")

    def test_only_earlier_slots_consumed_by_the_other_event_are_a_conflict(self):
        rows = {r["case"]: r for r in self.summary["cross"]}
        self.assertEqual({k: (v["cleared_by_2"], v["issued_by_6"], v["lost_from_6"]) for k, v in rows.items()},
                         {"1-2": ([5], [6], []), "2-2": ([5], [6, 7], []),
                          "1-6": ([7], [5, 6], []), "2-6": ([5, 6, 7], [5, 6], [5, 6])})
        self.assertEqual([k for k, r in rows.items() if r["conflict"]], ["2-6"])
        self.assertEqual(rows["1-6"]["post_slots"], [[5, 2414], [6, 2414], [7, 2414]])
        self.assertEqual(rows["2-6"]["post_slots"], [[5, 2415]])
        for name in (*rows, "field-3", "field-01", "field-6", True, 1, None):
            with self.assertRaises(ValueError):
                audit.route(name)
        audit.summary()["cross"][0]["order"].clear()
        self.assertEqual(audit.summary(), self.summary)

    def test_wrong_field_group_station_or_failure_owner(self):
        for change in ("group", "matrix", "order", "moved", "labels", "failure", "type"):
            obs = deepcopy(self.obs)
            data = obs["2"]
            if change == "group":
                data["routes"]["1"] = data["routes"]["8"]
            elif change == "matrix":
                data["matrix"]["2"] = data["matrix"]["4"]
            elif change == "order":
                obs["cross"]["1-6"]["order"].reverse()
            elif change == "moved":
                obs["cross"]["2-6"]["rows"][-1]["cleared"] = [7, 6, 5]
            elif change == "labels":
                data["controls"]["request_1_insert"] = data["controls"]["request_1_factory"]
            elif change == "failure":
                data["routes"]["2"][1] = data["controls"]["delivery_2_insert"]
            else:
                data["routes"]["1"][0]["selected"][0][1] = True
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._bind(obs)

    def test_mutation_of_each_callback_field_is_rejected(self):
        obs = deepcopy(self.obs)
        rows = [row for pair in obs["2"]["routes"].values() for row in pair]
        rows += [row for tag, row in obs["2"]["controls"].items() if tag.endswith(("_factory", "_insert"))]
        rows += [row for case in obs["cross"].values() for row in case["rows"]]
        self.assertEqual(len(rows), 32)
        for i, row in enumerate(rows):
            for key, value in row.items():
                with self.subTest(row=i, key=key), self.assertRaises(ValueError):
                    row[key] = ([*value, 0] if type(value) is list else
                                int(value) if type(value) is bool else "invalid")
                    audit._bind(obs)
                row[key] = value
        self.assertEqual(self.obs, obs)


if __name__ == "__main__":
    unittest.main()
