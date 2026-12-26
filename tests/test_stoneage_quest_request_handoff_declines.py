from copy import deepcopy
from dataclasses import replace
import unittest

from tools import stoneage_quest_request_handoff_declines as audit
from tools import stoneage_quest_request_handoff_recovery as handoff


class HandoffDeclines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = audit.confirmed()
        cls.plans = audit._plans(handoff)
        cls.routes = dict(audit._routes(handoff))

    def test_public_coverage_and_offsets(self):
        self.assertIs(type(self.pages), frozenset)
        self.assertIs(self.pages, audit.confirmed())
        self.assertEqual(audit.summary(), dict(
            contacts=174, profiles=44, confirmed=148, confirmed_profiles=38,
            by_prompt={234: 74, 235: 74}, reply_offsets={0: 136, 1: 9, 2: 3},
            owners_sha256=audit.OWNERS))
        for name, i, j in self.pages:
            row = self.routes[name][i]
            self.assertIs(row["decline"], True)
            self.assertIn(row["headers"][j], ([12, 234], [12, 235]))
            self.assertEqual(row["replies"][j], 4)

    def test_six_ordinary_prompts_have_no_separate_decline_in_these_sources(self):
        offers = {(name, i, j) for name, steps in self.plans.items() for i, s in enumerate(steps)
                  for j, header in enumerate(s.headers) if header in audit.OFFERS}
        self.assertEqual(offers - self.pages, {
            ("origin-23", 9, 0), ("origin-24", 9, 0), ("space-0", 0, 0),
            ("space-1", 0, 0), ("space-2", 0, 0), ("last-slot", 0, 1)})
        self.assertEqual(self.pages - offers, set())
        self.assertIn(("preloaded-71", 0, 2), self.pages)
        self.assertNotIn(("preloaded-71", 0, 0), self.pages)
        self.assertIn(("preloaded-71", 5, 2), self.pages)
        self.assertIn(("first-four-71", 0, 2), self.pages)

    def test_full_bag_and_keep_task_are_different_controls(self):
        unchanged = {k for k in self.pages if self.plans[k[0]][k[1]].commit_index == -1}
        self.assertEqual(unchanged, {("loaded-13", 6, 0), ("loaded-14", 3, 0), ("loaded-15", 3, 0)})
        for name in ("origin-23", "origin-24"):
            keep, cancel = self.plans[name][7:9]
            self.assertEqual(keep.headers, cancel.headers)
            self.assertEqual((keep.replies, cancel.replies), ((8, 1), (4, 1)))
            for i in (7, 8):
                self.assertNotIn((name, i, 0), self.pages)
                bad = dict(self.routes[name][i], decline=True)
                with self.assertRaisesRegex(ValueError, "prompt"):
                    audit._offset(self.plans[name][i], bad)

    def test_same_pages_cannot_lend_a_different_selection(self):
        routes = deepcopy(self.routes)
        left, right = routes["field-1"][0], routes["field-8"][0]
        self.assertNotEqual(left["selected"], right["selected"])
        self.assertEqual(self.plans["field-1"][0], self.plans["field-8"][0])
        routes["field-1"][0] = right
        with self.assertRaisesRegex(ValueError, "ownership"):
            audit._bind(self.plans, routes.items())

    def test_decline_is_typed_and_cannot_be_inferred_from_an_offer(self):
        step, row = self.plans["space-0"][0], self.routes["space-0"][0]
        self.assertIsNone(audit._offset(step, row))
        for value in (None, 0, 1, "true"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit._offset(step, dict(row, decline=value))
        routes = deepcopy(self.routes)
        routes["space-0"][0]["decline"] = True
        with self.assertRaisesRegex(ValueError, "ownership"):
            audit._bind(self.plans, routes.items())

    def test_unknown_shifted_and_duplicate_histories_fail_closed(self):
        routes = list(self.routes.items())
        for rows in (routes[:-1], routes + routes[:1], [("unknown", [])],
                     [(routes[0][0], routes[0][1][:-1])]):
            with self.assertRaises(ValueError):
                audit._bind(self.plans, rows)
        altered = dict(self.plans)
        ask, hand = altered["field-1"]
        altered["field-1"] = (replace(ask, site=21), hand)
        with self.assertRaisesRegex(ValueError, "ownership"):
            audit._bind(altered, routes)

    def test_only_one_offer_at_the_bound_position(self):
        step = self.plans["first-four-71"][0]
        row = self.routes["first-four-71"][0]
        changed = ((12, 235), *step.headers[1:])
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            audit._offset(replace(step, headers=changed), dict(row, headers=changed))
        with self.assertRaisesRegex(ValueError, "contact"):
            audit._offset(step, dict(row, replies=row["replies"][1:]))
