"""No private executable, resource directory or emulator required."""
from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_garuna as g


class Garuna(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = g.load_report()
        cls.data = cls.report["observations"]

    def test_six_fixed_owners_and_four_combinations(self):
        scope = g.source_scope()
        self.assertEqual(len(scope["sites"]), 6)
        self.assertEqual([scope["sites"][n]["key"][1] for n in sorted(scope["sites"])], list(range(6)))
        self.assertEqual(self.report, json.loads(g.serialize(self.report)))
        self.assertEqual(self.report["controlled_balance"], 99)
        self.assertFalse(any(self.report["limits"].values()))
        self.assertEqual(set(self.data["routes"]), {"23-25", "23-26", "24-25", "24-26"})

    def test_2414_retained_and_no_new_flag_for_unlabelled_exchange(self):
        for a, b in g.CASES:
            name = f"{a}-{b}"
            steps = self.data["routes"][name]
            self.assertTrue(all(s["post"][0][0] == [5, 2414] and s["decline"] for s in steps))
            self.assertEqual(steps[1]["replies"], [32, 4, 1] if a == 23 else [4, 1])
            self.assertEqual(steps[2]["selected"][0], [8, a-22])
            self.assertEqual(steps[3]["changes"][0][1][-1], ["take", -1])
            self.assertEqual(steps[3]["post"][1:3], [[b], [a]])
            self.assertEqual(steps[4]["post"], [[[5, 2414], [6, 2504 if b == 25 else 2503]], [], [a,b], 31, 20])
            self.assertEqual(g.digest(steps[-2:]), self.data["sentinel_zero"][name])

    def test_raw_partial_writes_are_not_a_safe_transaction(self):
        for b, cases in self.data["controls"].items():
            for fault in ("factory", "insert"):
                first, swap, grant = (cases[f"{i}_{fault}"] for i in range(3))
                self.assertFalse(first["post"][1])
                self.assertEqual(swap["cleared"], [6])
                self.assertEqual(swap["post"][1], [int(b)])
                self.assertEqual(grant["post"][0], [[5, 2414]])
                self.assertFalse(grant["inserted"] or grant["post"][1])
                self.assertIn(int(b), grant["post"][2])

    def test_control_boundaries(self):
        for b, cases in self.data["controls"].items():
            self.assertEqual(cases["no_prior"]["stop"], "_rand")
            self.assertEqual(cases["no_2414"]["post"][1], [int(b)])
            self.assertEqual(cases["abandon"]["post"][4], 19)
            self.assertEqual(len(cases["full"]["post"][0]), 15)
            for key in ("full", "repeat_first", "repeat_last", "other_last", "wrong_site"):
                self.assertFalse(cases[key]["changes"])

    def test_each_control_rejects_changed_callback_fields_before_pinning(self):
        for a, b in g.CONTROLLED:
            controls = self.data["controls"][str(b)]
            self.assertEqual(len(controls), 14)
            for key, row in controls.items():
                for field in row:
                    with self.subTest(b=b, key=key, field=field), self.assertRaises(ValueError):
                        altered = dict(controls)
                        altered[key] = dict(row, **{field: None})
                        g._expect_controls(a, b, altered)

    def test_no_2414_and_full_are_distinct_at_the_same_choice(self):
        for a, b in g.CONTROLLED:
            rows = self.data["controls"][str(b)]
            empty, full = rows["no_2414"], rows["full"]
            for field in ("selected", "headers", "replies", "stop"):
                self.assertEqual(empty[field], full[field])
            item = 2499 if b == 25 else 2500
            self.assertEqual(empty["post"], [[[5, item]], [b], [a], 31, 20])
            self.assertEqual(full["post"][1:], [[], [a], 31, 20])
            for changes in (dict(requested=[item + 1]), dict(changes=[]), dict(cleared=[6]),
                            dict(selected=[[8, a-22], [8, a-22], [8, a-22]]),
                            dict(inserted=[5.0]), dict(decline=0), dict(replies=[4, True]),
                            dict(replies=(4, 1)), dict(stop="_rand"), dict(extra=0)):
                with self.subTest(b=b, changes=changes), self.assertRaises(ValueError):
                    g._expect_controls(a, b, dict(rows, no_2414=dict(empty, **changes)))

    def test_control_inputs_are_bound_to_the_observed_pairs_sites_and_faults(self):
        rows = self.data["controls"]["25"]
        for a, b in ((23, 26), (24, 25), (23.0, 25), (23, 25.0)):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                g._expect_controls(a, b, rows)
        specs = list(g._controls(23, 25))
        index = next(i for i, case in enumerate(specs) if case[0] == "1_factory")
        tag, site, actor, fault = specs[index]
        for changed in ((tag, 1, actor, fault), (tag, float(site), actor, fault),
                        (tag, site, replace(actor, level=1), fault),
                        (tag, site, replace(actor, field17=20.0), fault),
                        (tag, site, replace(actor, ids=actor.ids[::-1]), fault),
                        (tag, site, replace(actor, now=(), end=(23, 25)), fault),
                        (tag, site, actor, "insert")):
            cases = specs.copy()
            cases[index] = changed
            with self.subTest(changed=changed), patch.object(g, "_controls", return_value=cases):
                with self.assertRaises(ValueError):
                    g._expect_controls(23, 25, rows)

    def test_tampered_success_page_slot_and_flag_fail_before_pinning(self):
        for idx, key, value in ((1, "headers", [[12,235],[1,430]]), (2, "selected", [[8,2]]),
                                (3, "inserted", [True]), (4, "cleared", []), (4, "post", [])):
            rows = deepcopy(self.data["routes"]["23-25"])
            rows[idx][key] = value
            with self.assertRaises(ValueError):
                g._expect_route(23, 25, rows)
        rows = deepcopy(self.data["routes"]["23-25"])
        rows[3]["post"][1].append(-1)
        with self.assertRaises(ValueError):
            g._expect_route(23, 25, rows)

    def test_forged_rollback_unmeasured_contrast_and_modified_limits(self):
        for change in ("fault", "sentinel", "limits", "balance"):
            copy = deepcopy(self.report)
            obs = copy["observations"]
            if change == "fault":
                obs["controls"]["25"]["2_factory"]["post"][2] = [23]
            elif change == "sentinel":
                obs["sentinel_zero"]["24-25"] = obs["sentinel_zero"]["23-25"]
            elif change == "limits":
                copy["limits"]["travel"] = True
            else:
                copy["controlled_balance"] = 3000
            with self.assertRaises(ValueError):
                g.verify(copy)
