from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_quartet_handoffs as qa
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_probe import Start


class QuartetHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs = qa.quartet.load_report()["observations"]

    def test_scope_and_unchanged_rows(self):
        self.assertEqual(qa.names(), ("route-10", "route-11", "declined-10", "declined-11",
                                      "cancelled-10", "cancelled-11", "loaded-12", "loaded-13",
                                      "loaded-14", "loaded-15"))
        self.assertEqual([len(qa.route(name)) for name in qa.names()], [7, 7, 8, 8, 5, 5, 7, 7, 4, 4])
        self.assertEqual(qa.summary()["counts"], dict(routes=10, steps=62, pages=127, changed=57,
                                                     unchanged=5, failures=10, factory=5, insert=5))
        self.assertFalse(any(qa.summary()["limits"].values()))
        for wrong in (10, True, ["route-10"], "loaded-11", "route-12", "10_factory_1"):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                qa.route(wrong)

    def test_five_fields_and_physical_slots_follow_every_contact(self):
        for name in qa.names():
            steps = qa.route(name)
            self.assertIs(type(steps), tuple)
            self.assertEqual(steps[0].before.end, (4,))
            self.assertEqual(steps[0].before.level, 30)
            for previous, current in zip(steps, steps[1:]):
                self.assertEqual(previous.post_slots, current.slots)
                self.assertEqual(previous.after, current.before)
            for step in steps:
                self.assertIs(type(step), Step)
                self.assertEqual(step.commit_index == -1, step.after == step.before)
                bag = dict(step.slots)
                for slot in step.cleared:
                    del bag[slot]
                for slot, item in step.grants:
                    self.assertNotIn(slot, bag)
                    bag[slot] = item
                self.assertEqual(tuple(sorted(bag.items())), step.post_slots)
                self.assertEqual(tuple(n for _, n in step.post_slots), step.after.ids)

    def test_two_orders_and_dual_finish(self):
        for first in (10, 11):
            steps = qa.route(f"route-{first}")
            self.assertEqual([s.site for s in steps], [9, first, 21-first, 12, 11, 10, 9])
            self.assertEqual([s.commit_index for s in steps], [0, 0, 0, 1, 1, 1, 1])
            self.assertEqual(steps[1].after.now, (9, first))
            self.assertEqual(steps[3].grants, ((5, 2419), (6, 2420)))
            self.assertEqual(steps[4].cleared, (6,))
            self.assertEqual(steps[4].after, Start((2419, 1052), (9, 10), (4, 11), 30, 21))
            self.assertEqual(steps[5].cleared, (5,))
            self.assertEqual(steps[5].after, Start((2421, 1052), (9,), (4, 10, 11, 12), 30, 21))
            self.assertEqual(steps[6].after, Start((2421, 1052, 1357), (), (4, 9, 10, 11, 12), 30, 21))

    def test_cancel_is_button_four_and_keep_is_button_eight(self):
        for first in (10, 11):
            cancel = qa.route(f"cancelled-{first}")
            keep = qa.route(f"declined-{first}")
            self.assertEqual(cancel[:4], keep[:4])
            self.assertEqual(keep[:4]+keep[5:], qa.route(f"route-{first}"))
            self.assertEqual(cancel[-1].headers, ((12, 232), (1, 231)))
            self.assertEqual(cancel[-1].headers, keep[4].headers)
            self.assertEqual((cancel[-1].replies, cancel[-1].commit_index), ((4, 1), 0))
            self.assertEqual((keep[4].replies, keep[4].commit_index), ((8, 1), -1))
            self.assertEqual(cancel[-1].after, Start((2419, 2420), (9, 11), (4,), 30, 19))
            self.assertEqual(keep[4].after, keep[4].before)

    def test_all_four_capacity_edges(self):
        success = qa.route("loaded-12")
        self.assertEqual(success[-1].post_slots[-3:], ((17, 2421), (18, 1052), (19, 1357)))
        self.assertEqual(success[-1].post_slots[:12], tuple((k, 2479) for k in range(5, 17)))
        for used, site in ((13, 9), (14, 12), (15, 12)):
            last = qa.route(f"loaded-{used}")[-1]
            self.assertEqual((last.site, last.commit_index), (site, -1))
            self.assertEqual((last.cleared, last.grants), ((), ()))
            self.assertEqual(last.headers, ((12, 235), (1, 430), (1, 231)))
            self.assertEqual(last.replies, (4, 1, 1))
            self.assertEqual(last.slots, last.post_slots)
            self.assertEqual(len(last.slots), 15 if used == 13 else used)

    def test_failure_prefixes_and_sparse_slots_are_not_repaired(self):
        self.assertEqual(Counter(f for _, _, f, _, _ in qa.failed()), dict(factory=5, insert=5))
        self.assertEqual(len(set(r[:4] for r in qa.failed())), 10)
        for name, i, fault, target, step in qa.failed():
            success = qa.route(name)[i]
            self.assertEqual(name, "route-10")
            self.assertEqual((step.site, step.before, step.slots), (success.site, success.before, success.slots))
            self.assertEqual(step.cleared, success.cleared)
            self.assertEqual(step.grants, success.grants[:target-1])
            self.assertNotEqual(step.post_slots, success.post_slots)
            self.assertEqual(step.commit_index, 1)
            if i == 3:
                self.assertEqual(step.post_slots, () if target == 1 else ((5, 2419),))
                self.assertEqual(step.before == step.after, target == 1)
            elif i == 4:
                self.assertEqual(step.after, Start((2419,), (9, 10), (4, 11), 30, 21))
            elif i == 5:
                self.assertEqual(step.post_slots, ((6, 1052),))
                self.assertEqual(step.after, Start((1052,), (9,), (4, 10, 11, 12), 30, 21))
            else:
                self.assertEqual(i, 6)
                self.assertEqual(step.after, Start((2421, 1052), (), (4, 9, 10, 11, 12), 30, 21))

    def test_reject_incomplete_or_reassigned_routes(self):
        for label in ("truncated", "extra", "wrong_order", "wrong_button", "false_phase", "inserted", "hole",
                      "lost_field", "missing_finish", "wrong_fault", "missing_failure"):
            data = deepcopy(self.obs)
            rows = data["routes"]["10"]
            controls = data["controls"]
            if label == "truncated":
                data["loaded"]["13"].pop()
            elif label == "extra":
                data["routes"]["12"] = rows
            elif label == "wrong_order":
                data["routes"]["11"] = rows
            elif label == "wrong_button":
                data["declined_10"]["10"][4]["replies"][0] = 4
            elif label == "false_phase":
                rows[1]["changes"][0][0] = True
            elif label == "inserted":
                controls["12_insert_2"]["inserted"].append(6)
            elif label == "hole":
                controls["10_factory_1"]["post"][0][0][0] = 5
            elif label == "lost_field":
                controls["11_insert_1"]["post"][4] = 20
            elif label == "missing_finish":
                rows[5]["changes"][0][1].pop()
            elif label == "wrong_fault":
                controls["12_factory_2"] = controls["12_insert_2"]
            else:
                del controls["9_insert_1"]
            with self.subTest(label=label), self.assertRaises(ValueError):
                qa._bind(data)

    def test_all_columns_checked_for_successes_noops_and_faults(self):
        pairs = []
        for name, group, key, _, _, expected in qa._cases():
            pairs.extend(zip(qa.route(name), self.obs[group][key], expected, strict=True))
        templates = qa.quartet._expected_route(10)
        for name, i, fault, target, step in qa.failed():
            control = self.obs["controls"][f"{step.site}_{fault}_{target}"]
            pairs.append((step, control, qa._failure_template(templates[i], fault, target)))
        self.assertEqual(len(pairs), 72)
        for index, (step, row, expected) in enumerate(pairs):
            self.assertEqual(len(row), 10)
            for col, value in row.items():
                changed = tuple(value) if type(value) is list else int(value) if type(value) is bool else "invalid"
                with self.subTest(index=index, column=col), self.assertRaises(ValueError):
                    qa._step(step.site, step.before, step.slots, dict(row, **{col: changed}), expected)


if __name__ == "__main__":
    unittest.main()
