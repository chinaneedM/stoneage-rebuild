from copy import deepcopy
import json
import unittest

from tools import stoneage_quest_request_mail_origins as mail


class MailOrigins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = mail._sources()
        cls.result = mail.report()

    def test_numbered_writers_and_item_sources(self):
        doc = self.result
        self.assertEqual(doc, json.loads(mail.serialize(doc)))
        self.assertFalse(any(doc["limits"].values()))
        self.assertEqual(doc["counts"], dict(numbered_writers=2, conflict_histories=1,
                                             independent_issues=3, refill_openings=6,
                                             refill_insertions=4, mail_stops=2, bag_sections=10,
                                             bag_controls=30, service_returns=0, continuous_completions=0))
        scope = doc["scope"]
        self.assertEqual(scope["setters"], [[mail.MAIL, 1, 38], [mail.HAND, 0, 37]])
        self.assertEqual(scope["unresolved_grants"], [["quiz/equiz_03", 0, "GetRandItem"]])
        grants = [row for row in scope["numeric_operations"] if row[2] == "GetItem"]
        self.assertEqual(grants, [[mail.MAIL, 0, "GetItem", 2687]] +
                         [[mail.HAND, n, "GetItem", 2697] for n in range(3)])

    def test_reused_prefix_and_failures_are_not_new_sources(self):
        origin = self.result["origins"]
        self.assertEqual(origin["last_valid"], [[[5, 2687]], [37], [], 50, 20])
        self.assertEqual(origin["rejected"], [[[5, 2697]], [37], [37], 50, 20])
        self.assertEqual(origin["calls"][0][1][-3:], [["take", 38], ["clear", 38], ["finish", 37]])
        self.assertEqual(origin["reused_by"], "37/0")
        self.assertFalse(origin["retry_observed"])
        self.assertEqual(origin["fault_post_equals_no_letter_input"], ["factory", "insert"])
        issue = origin["independent_issues"]
        self.assertEqual(issue["other_issue"]["post"], [[[5, 2697]], [], [], 40, 20])
        self.assertEqual(issue["no_letter"]["before"], [[], [37], [], 50, 20])
        self.assertEqual(issue["low_38"]["post"], [[[5, 2687], [6, 2697]], [37], [], 49, 20])

    def test_refills_do_not_establish_active_38(self):
        rows = self.result["refills"]
        self.assertEqual([r["inserted"] for r in rows], [[5], [19], []] * 2)
        self.assertEqual([r["group"] for r in rows], [1, 1, 1, 2, 2, 2])
        first, other = self.result["mail_inputs"]
        self.assertEqual(rows[3]["before"], first)
        self.assertEqual(rows[3]["opening_post"], [[[5, 2697]], [], [37], 50, 20])
        self.assertEqual(other, [[[5, 2697]], [38], [37], 50, 20])
        self.assertEqual(self.result["comparison"]["refill_to_supplied_38_differences"], ["now"])
        for r in rows:
            self.assertEqual(r["before"][1:], r["opening_post"][1:])

    def test_bag_confirmations_are_stops_only(self):
        self.assertEqual([r["script"] for r in self.result["bags"]], list(mail.BAGS))
        self.assertEqual(self.result["comparison"]["issue_to_bag_differences"],
                         dict(other_issue=["level"], no_letter=["now", "level"],
                              low_38=["slots", "now", "level"]))
        for bag in self.result["bags"]:
            self.assertEqual(bag["before"], [[[5, 2697]], [], [], 1, 20])
            self.assertEqual(bag["stop"], "_NPC_RandItemGet")
            self.assertNotIn("post", bag)
            self.assertEqual(bag["cleared"], [5])
            self.assertEqual([r["cleared"] for r in bag["controls"]], [[6], [5], [5, 6]])
            self.assertEqual([r["observed_remaining"] for r in bag["controls"]],
                             [[[5, 2416]], [[6, 2416]], []])

    def test_reject_alternate_numeric_and_multiple_assignments(self):
        blocks = mail.frozen_catalogue()["source_event_blocks"]
        multi = [[p, i, ids] for (p, i), ids in mail.writers.MULTI.items()]
        changed = deepcopy(multi)
        changed[0][2].append(37)
        with self.assertRaises(ValueError):
            mail._scope(blocks, changed)
        for key, item in (("end_set_flags", 38), ("GetItem", 2687), ("GetRandItem", 2697)):
            duplicate = list(blocks)
            row = duplicate[0] = deepcopy(duplicate[0])
            if key == "end_set_flags":
                row[key].append(item)
            else:
                row["item_numeric_refs"].setdefault(key, []).append(item)
            with self.subTest(key=key), self.assertRaises(ValueError):
                mail._scope(duplicate, multi)

    def test_reject_shuffled_slots_missing_flags_and_inferred_returns(self):
        for path, value in (
            (("replay", 1, "post", 1), [38]),
            (("original", "controls", "duplicate", "cleared"), [5]),
            (("original", "controls", "factory", "inserted"), [5]),
            (("original", "controls", "no_letter", "post", 1), [38]),
            (("original", "controls", "other_issue", "post", 3), 1),
            (("original", "independent", "supplied_38", "post"), []),
            (("refill", 0, "group"), True),
            (("refill", 1, "input", 2), []),
            (("refill", 1, "one_free", "inserted"), [5]),
            (("refill", 1, "full", "post", 1), [38]),
            (("refill", 1, "replies"), [4]),
            (("decisions", 0, "before", 1), [38]),
            (("decisions", 1, "section"), self.result["bags"][1]["section"]),
            (("decisions", 1, "before", 3), 40),
            (("decisions", 1, "scans", -1, 2, "EventDelItem"), [True]),
            (("decisions", 1, "scans", -1, 6), []),
            (("decisions", 2, "post"), []),
            (("controls", 0, "cleared"), [5]),
            (("controls", 1, "observed_remaining"), [[5, 2416]]),
            (("controls", -1, "before", 1), []),
        ):
            data = cursor = json.loads(self.source)
            for key in path[:-1]:
                cursor = cursor[key]
            cursor[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                mail._review(data)


if __name__ == "__main__":
    unittest.main()
