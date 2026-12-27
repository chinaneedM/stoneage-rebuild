from collections import Counter
from copy import deepcopy
from dataclasses import replace
import unittest

from tools import stoneage_quest_request_garuna_handoffs as qa
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_probe import Start


class GarunaHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs = qa.garuna.load_report()["observations"]

    def test_four_script_sequences_only(self):
        self.assertEqual(qa.names(), ("garuna-23-25", "garuna-23-26", "garuna-24-25", "garuna-24-26"))
        summary = qa.summary()
        self.assertEqual(summary["counts"], dict(routes=4, steps=20, pages=42, changed=20, unchanged=0,
                                                 failures=12, abandons=2, sentinel_comparisons=4))
        self.assertEqual(summary["travel_boundary"], 31204)
        self.assertFalse(any(summary["limits"].values()))
        for key in ("garuna-25", "23-25", "abandon", "garuna-24-24", 24, False, ["garuna-24-25"]):
            with self.subTest(key=key), self.assertRaises(ValueError):
                qa.route(key)

    def test_groups_and_physical_slots_across_the_five_contacts(self):
        for a in (23, 24):
            for b in (25, 26):
                path = qa.route(f"garuna-{a}-{b}")
                prefix = (2, 3) if a == 23 else (5, 6)
                suffix = (1, 4, 1) if b == 25 else (4, 1, 4)
                self.assertEqual(tuple(s.site for s in path), prefix+suffix)
                self.assertTrue(all(type(s) is Step for s in path))
                self.assertEqual(tuple(s.commit_index for s in path), (0, 2 if a == 23 else 1, 0, 0, 1))
                self.assertEqual(path[1].replies, (32, 4, 1) if a == 23 else (4, 1))
                self.assertEqual(path[0].before, Start(level=31))
                self.assertEqual(path[1].after, Start((2414,), (), (a,), 31))
                self.assertEqual(path[0].grants, ((5, 2414),))
                self.assertEqual(path[1].grants, ())
                self.assertEqual(path[1].cleared, ())
                items = (2499, 2502, 2504) if b == 25 else (2500, 2501, 2503)
                for i, (step, item) in enumerate(zip(path[2:], items, strict=True)):
                    self.assertEqual(step.cleared, (6,) if i else ())
                    self.assertEqual(step.grants, ((6, item),))
                    self.assertEqual(step.post_slots, ((5, 2414), (6, item)))
                for left, right in zip(path, path[1:]):
                    self.assertEqual((left.after, left.post_slots), (right.before, right.slots))
                self.assertEqual(path[-1].after, Start((2414, items[-1]), (), (a, b), 31))

    def test_sentinel_return_controls_are_two_contact_digests(self):
        for tag, rows in self.obs["routes"].items():
            path = qa.route("garuna-" + tag)
            self.assertEqual(rows[3]["changes"][0][1][-1], ["take", -1])
            self.assertEqual(self.obs["sentinel_zero"][tag], qa.digest(rows[-2:]))
            self.assertFalse(any(-1 in s.after.now+s.after.end for s in path))
            self.assertEqual(path[3].before.now, path[3].after.now)
            self.assertEqual(path[3].before.end, path[3].after.end)

    def test_abandonments_are_independent_and_keep_both_items(self):
        self.assertEqual([r[:2] for r in qa.abandoned()], [("garuna-23-25", 3), ("garuna-24-26", 3)])
        for name, index, abandon in qa.abandoned():
            path = qa.route(name)
            self.assertEqual(abandon.site, path[2].site)
            self.assertNotEqual(abandon.site, path[index].site)
            self.assertEqual(abandon.before, path[index].before)
            self.assertEqual(abandon.after, replace(abandon.before, now=(), field17=19))
            self.assertEqual(abandon.post_slots, path[2].post_slots)
            self.assertEqual((abandon.cleared, abandon.grants), ((), ()))
            self.assertEqual(abandon.headers, ((12, 232), (1, 231)))
            self.assertEqual((abandon.replies, abandon.commit_index), ((4, 1), 0))
            self.assertNotIn(abandon, path)

    def test_only_the_measured_pairs_have_failed_grants(self):
        failures = qa.failed()
        self.assertEqual({r[:4] for r in failures}, {(name, i, kind, 1)
                         for name in ("garuna-23-25", "garuna-24-26")
                         for i in (2, 3, 4) for kind in ("factory", "insert")})
        self.assertEqual(Counter(x[2] for x in failures), dict(factory=6, insert=6))
        for name, i, _, _, step in failures:
            parent = qa.route(name)[i]
            self.assertEqual((step.site, step.before, step.slots), (parent.site, parent.before, parent.slots))
            self.assertEqual(step.grants, ())
            self.assertEqual(step.post_slots, ((5, 2414),))
            self.assertEqual(step.cleared, () if i == 2 else (6,))
            self.assertEqual(step.commit_index, 1 if i == 4 else 0)
            self.assertEqual(step.replies, (4, 1) if i == 4 else (4,))
            self.assertEqual(step.after, replace(parent.after if i == 4 else parent.before, ids=(2414,)))
            self.assertNotEqual(step.after, parent.after)

    def test_reject_wrong_sentinel_even_with_recomputed_control(self):
        for kind in ("dropped", "stored", "operand", "tail", "other_digest"):
            obs = deepcopy(self.obs)
            rows = obs["routes"]["23-25"]
            if kind == "dropped":
                rows[3]["changes"][0][1].pop()
            elif kind == "stored":
                rows[3]["post"][1].append(-1)
            elif kind == "operand":
                rows[3]["changes"][0][1][-1][1] = 25
            elif kind == "tail":
                rows[4]["post"][2] = [25]
            obs["sentinel_zero"]["23-25"] = (qa.digest(rows[-2:]) if kind != "other_digest"
                                               else obs["sentinel_zero"]["24-25"])
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                qa._bind(obs)

    def test_revisit_and_wrong_site_controls_are_not_extra_route_steps(self):
        for a, b in qa.CONTROLLED:
            route = qa.route(f"garuna-{a}-{b}")
            controls = self.obs["controls"][str(b)]
            same, other = controls["repeat_last"], controls["other_last"]
            self.assertEqual(len(route), 5)
            self.assertEqual(same["post"], qa.garuna._post(route[-1].after))
            self.assertEqual(same["post"], other["post"])
            self.assertEqual([r["selected"][0] for r in (same, other)], [[9, 1], [5, 1]])
            for r in (same, other):
                self.assertEqual((r["headers"], r["replies"], r["changes"]), ([[4, 231]], [4], []))
            for key, replacement in (("repeat_last", other), ("other_last", same),
                                     ("no_2414", dict(controls["no_2414"], requested=[])),
                                     ("full", dict(controls["full"], replies=[1])),
                                     ("no_prior", dict(controls["no_prior"], stop="return"))):
                bad = deepcopy(self.obs)
                bad["controls"][str(b)][key] = replacement
                with self.subTest(a=a, b=b, key=key), self.assertRaises(ValueError):
                    qa._bind(bad)
        cases = self.obs["controls"]["26"]
        wrong, repeat = cases["wrong_site"], cases["repeat_first"]
        self.assertEqual(wrong["selected"], repeat["selected"])
        self.assertEqual(wrong["post"][1:3], [[24], []])
        self.assertEqual(repeat["post"][1:3], [[], [24]])
        bad = deepcopy(self.obs)
        bad["controls"]["26"]["repeat_first"] = wrong
        with self.assertRaises(ValueError):
            qa._bind(bad)

    def test_wrong_branch_page_slot_or_control(self):
        for kind in ("prefix", "group", "phase", "position", "abandon", "retained", "fault", "invented",
                     "missing", "wrong_item"):
            obs = deepcopy(self.obs)
            path = obs["routes"]["24-26"]
            controls = obs["controls"]["26"]
            if kind == "prefix":
                obs["routes"]["23-26"][1]["headers"].pop(0)
            elif kind == "group":
                path[2]["selected"][0][1] = 1
            elif kind == "phase":
                path[0]["changes"][0][0] = True
            elif kind == "position":
                path[3]["cleared"] = [5]
            elif kind == "abandon":
                controls["abandon"]["replies"][0] = 8
            elif kind == "retained":
                controls["abandon"]["post"][0].pop()
            elif kind == "fault":
                controls["1_factory"] = controls["1_insert"]
            elif kind == "invented":
                controls["2_insert"]["inserted"] = [6]
            elif kind == "missing":
                del controls["0_insert"]
            else:
                controls["0_factory"]["requested"] = [2499]
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                qa._bind(obs)


if __name__ == "__main__":
    unittest.main()
