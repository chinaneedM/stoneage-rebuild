from copy import deepcopy
from dataclasses import FrozenInstanceError
import json
import unittest

from tools import stoneage_quest_request_delivery_evidence as evidence
from tools.stoneage_quest_request_probe import Start


def _mutation(value):
    # Use a normally equal scalar of the wrong type where possible.
    if type(value) is bool:
        return int(value)
    if type(value) is int:
        return bool(value) if value in (0, 1) else float(value)
    if type(value) is list:
        return [_mutation(value[0]), *value[1:]] if value else [0]
    return "changed"


class DeliveryEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = evidence.branches.load_report()["observations"]["17"]

    def test_scope_and_summary_are_isolated(self):
        result = evidence.summary()
        self.assertEqual(result["counts"], dict(routes=3, steps=6, revisits=6, controls=21,
                                                without_flag=3, missing_item=12, factory=3, insert=3))
        self.assertEqual(result["preloaded"], [2457, 2458, 2459])
        self.assertFalse(any(result["limits"].values()))
        self.assertEqual(json.loads(json.dumps(result)), result)
        result["counts"].clear()
        result["destinations"].clear()
        self.assertEqual(evidence.summary()["counts"]["steps"], 6)
        self.assertEqual(len(evidence.summary()["destinations"]), 3)

    def test_physical_handoff_and_exact_commit_pages(self):
        before = Start((2457, 2458, 2459))
        ready = Start((2457, 2458, 2459, 2505), (17,))
        for site, item in ((171, 2462), (172, 2460), (173, 2461)):
            with self.subTest(site=site):
                ask, hand = evidence.route(site)
                self.assertEqual((ask.site, hand.site), (174, site))
                self.assertEqual((ask.before, ask.after), (before, ready))
                self.assertEqual((hand.before, hand.after), (ready, Start((item,), end=(17,))))
                self.assertEqual(ask.slots, ((5, 2457), (6, 2458), (7, 2459)))
                self.assertEqual(ask.post_slots, ask.slots + ((8, 2505),))
                self.assertEqual((ask.cleared, ask.grants), ((), ((8, 2505),)))
                self.assertEqual(ask.post_slots, hand.slots)
                self.assertEqual(hand.cleared, (5, 6, 7, 8))
                self.assertEqual(hand.post_slots, ((5, item),))
                self.assertEqual(hand.grants, hand.post_slots)
                self.assertEqual((ask.headers, hand.headers), (((12, 234), (1, 231)), ((12, 235), (1, 430))))
                self.assertEqual(ask.replies, hand.replies)
                self.assertEqual(ask.replies, (4, 1))
                self.assertEqual((ask.commit_index, hand.commit_index), (0, 1))

    def test_only_integer_destinations_and_frozen_steps(self):
        for wrong in (174, 0, -1, True, None, 171.0, "171", [171]):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                evidence.route(wrong)
        plan = evidence.route(171)
        self.assertIs(type(plan), tuple)
        with self.assertRaises(FrozenInstanceError):
            plan[1].site = 172
        with self.assertRaises(TypeError):
            plan[0].headers[0][0] = 0

    def test_every_column_in_all_33_contacts_is_bound(self):
        data = deepcopy(self.data)
        rows = [row for path in data["routes"].values() for row in path]
        rows += [row for key, row in data["controls"].items()
                 if key.startswith(("without_flag_", "missing_", "delivery_"))]
        self.assertEqual(len(rows), 33)
        for index, row in enumerate(rows):
            self.assertEqual(set(row), {"headers", "replies", "stop", "selected", "decline", "changes",
                                        "requested", "cleared", "inserted", "post"})
            for key, original in row.items():
                with self.subTest(row=index, column=key), self.assertRaises(ValueError):
                    row[key] = _mutation(original)
                    evidence._bind(data)
                row[key] = original
        self.assertEqual(data, self.data)

    def test_no_substitution_between_branch_outcomes(self):
        for key in ("without_flag_171", "missing_171_2505", "delivery_171_factory", "delivery_171_insert"):
            data = deepcopy(self.data)
            data["routes"]["171"][1] = data["controls"][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                evidence._bind(data)
        data = deepcopy(self.data)
        data["routes"]["171"] = data["routes"]["172"]
        with self.assertRaises(ValueError):
            evidence._bind(data)

    def test_failures_keep_clear_and_finish_without_a_reward(self):
        for site in evidence.SITES:
            factory, insert = [self.data["controls"][f"delivery_{site}_{kind}"] for kind in ("factory", "insert")]
            self.assertNotIn(["insert"], factory["changes"][0][1])
            self.assertIn(["insert"], insert["changes"][0][1])
            for row in (factory, insert):
                self.assertEqual(row["inserted"], [])
                self.assertEqual(row["cleared"], [5, 6, 7, 8])
                self.assertEqual(row["post"], [[], [], [17], 1, 20])
            data = deepcopy(self.data)
            data["controls"][f"delivery_{site}_insert"] = factory
            with self.assertRaises(ValueError):
                evidence._bind(data)

    def test_missing_extra_or_changed_structure(self):
        for target in ("route", "revisit", "control", "extra", "tuple", "late", "reward", "flag"):
            data = deepcopy(self.data)
            path = data["routes"]["171"]
            if target == "route":
                del data["routes"]["173"]
            elif target == "revisit":
                path.pop()
            elif target == "control":
                del data["controls"]["missing_173_2457"]
            elif target == "extra":
                path[3]["reply"] = 1
            elif target == "tuple":
                path[0]["headers"][0] = tuple(path[0]["headers"][0])
            elif target == "late":
                path[0]["changes"][0][0] = 2
            elif target == "reward":
                path[1]["post"][0][0][1] = 2460
            elif target == "flag":
                path[3]["post"][2] = [17.0]
            with self.subTest(target=target), self.assertRaises(ValueError):
                evidence._bind(data)


if __name__ == "__main__":
    unittest.main()
