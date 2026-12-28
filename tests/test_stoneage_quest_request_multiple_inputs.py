"""Bind the final contacts of complete multiple-section intervals to their original trials."""
from copy import deepcopy
from functools import cache
import json
import unittest

from tools import stoneage_quest_request_multiple_inputs as audit


class MultipleInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.openings = audit.outcomes.report()["entries"]
        cls.portfolio = {e["number"]: e for e in audit.multiple.report()["entries"]}

    def at(self, i):
        return [r for r in self.rows if r["index"] == i]

    def test_interval_denominator_and_distinct_addresses(self):
        s = self.doc["summary"]
        self.assertEqual((s["portfolio"], s["numbers"], s["without_windows"]), (13, 9, [6, 21, 27, 31]))
        self.assertEqual((s["windows"], s["openings"], s["traces"]), (18, 12, 14))
        self.assertEqual(s["matches"], dict(same_input=6, field30_only=3, different_input=9))
        self.assertEqual(s["different_fields"], dict(slots=5, now=5, end=7, level=4, field17=2, field30=3))
        self.assertEqual((s["same_address"], s["other_witnesses_same_input"],
                          s["same_post_different_input"], s["recorded_alternatives"]), (6, 2, 2, 4))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"], "7bc6536ad9370294720929774535109eb4e6cb56de2a311fd6bd343059cc6cc8")
        self.assertFalse(any(self.doc["limits"].values()))
        with self.assertRaises(ValueError):
            audit._summary([self.rows[0], deepcopy(self.rows[0])])

    def test_same_trial_previous_return_and_exact_terminal_owner(self):
        load = cache(audit._load)
        for r in self.rows:
            doc = load(r["source"], r["blob"])
            first, last = r["interval"]
            parent = r["position"][:-1]
            self.assertEqual(r["request_position"], [*parent, first])
            self.assertEqual(r["previous_position"], [*parent, last-1])
            self.assertEqual(r["position"], [*parent, last])
            for part in parent:
                doc = doc[part]
            self.assertEqual([audit.digest(doc[i]) for i in (first, last-1, last)],
                             [r["request_trace"], r["previous_trace"], r["trace"]])
            self.assertEqual(r["before"], doc[last-1]["post"])
            self.assertEqual(r["post"], doc[last]["post"])
            self.assertEqual([r["ordinal"], r["group"]], doc[last]["selected"][0])
            self.assertEqual(r["header"], [0, *doc[last]["headers"][0]])
            target = self.openings[r["index"]]
            for key in ("number", "script", "ordinal", "group", "section", "header"):
                self.assertEqual(target[key], r[key])
            self.assertEqual((target["before"], target["field30"]), (r["opening_before"], r["opening_field30"]))
            self.assertEqual(any(w["same_address"] for w in r["comparisons"]), not r["differs"])
        self.assertEqual(sorted(r["index"] for r in self.rows if not r["differs"]), [26, 27, 28, 34, 48, 177])

    def test_branch_matrix_and_terminal_digest_collision(self):
        self.assertEqual([r["differs"] for r in self.at(47)], [dict(field30=1), dict(field30=8)])
        for r in self.at(47):
            self.assertEqual((r["opening_status"], r["comparisons"]), ("opening_only", []))
        exact, other = self.at(48)
        self.assertEqual(exact["trace"], other["trace"])
        self.assertNotEqual(exact["position"], other["position"])
        self.assertEqual((other["match"], other["differs"]), ("field30_only", dict(field30=4)))
        w, = other["comparisons"]
        self.assertTrue(w["same_trace"] and w["same_post"])
        self.assertFalse(w["same_input"] or w["same_address"])
        self.assertTrue(other["recorded_alternative"])
        self.assertFalse(exact["recorded_alternative"])
        doc = audit._load(exact["source"], exact["blob"])
        for r in self.at(47) + self.at(48):
            check = r["request_matrix"]
            cell = audit._at(doc, check["position"])
            self.assertEqual(audit.digest(cell), check["trace"])
            self.assertEqual(cell[0], audit._at(doc, r["request_position"])["selected"][0])
            self.assertEqual(str(r["field30"]), check["position"][-2])
        self.assertTrue(all(r["request_matrix"] is None for r in self.rows if r["number"] != 2))

    def test_equal_post_does_not_erase_the_different_active_flag(self):
        full, = self.at(17)
        self.assertEqual(full["differs"], {"now": [4]})
        self.assertEqual((full["requested"], full["inserted"], full["end_added"]), ([2418], [], [4]))
        w, = full["comparisons"]
        self.assertTrue(w["same_post"])
        self.assertFalse(w["same_input"] or w["same_trace"] or w["same_address"])
        self.assertEqual(w["position"][-1], "without-flag")
        self.assertEqual(full["position"][-2:], ["full_relay", 2])

    def test_physical_order_and_separate_unverified_exchange_inputs(self):
        transfer, = self.at(24)
        self.assertEqual(transfer["before"][0], [[5, 2414], [6, 2425], [7, 2424]])
        self.assertEqual(transfer["opening_before"][0], [[5, 2414], [6, 2424], [7, 2425]])
        self.assertEqual(transfer["differs"], {"slots": transfer["before"][0]})
        self.assertTrue(transfer["recorded_alternative"])
        for r, n in zip(self.at(38), (39, 40, 42), strict=True):
            self.assertEqual(r["differs"], {"end": [4, n]})
            self.assertEqual(r["post"][2], [4, n, 46])
            self.assertEqual(r["owner_status"], "unverified_exchange")
            self.assertFalse(r["recorded_alternative"])
            self.assertEqual(r["opening_status"], "opening_only")

    def test_same_final_inputs_in_two_real_orders_still_differ_from_openings(self):
        repeated = self.doc["summary"]["repeated"]
        self.assertEqual([(r["index"], r["same_field30"]) for r in repeated],
                         [(47, False), (48, False), (52, True), (55, True)])
        for i, flags, inc in ((52, [10, 12], 0), (55, [11], 1)):
            a, b = self.at(i)
            self.assertEqual((a["before"], a["trace"]), (b["before"], b["trace"]))
            self.assertNotEqual(a["position"], b["position"])
            self.assertNotEqual(a["interval"], b["interval"])
            self.assertEqual((a["end_added"], a["field17_delta"]), (flags, inc))
            self.assertEqual(a["match"], "different_input")
            self.assertEqual(a["opening_status"], "opening_only")

    def test_station_failure_controls_are_not_additional_intervals(self):
        end, = self.at(177)
        self.assertEqual(end["inserted"], [10])
        self.assertEqual(end["before"][0], end["post"][0][:-1])
        success, factory, insert = end["comparisons"]
        self.assertTrue(success["same_address"] and success["same_trace"] and success["same_post"])
        for w in (factory, insert):
            self.assertEqual(w["status"], "missing_item")
            self.assertTrue(w["same_input"])
            self.assertFalse(w["same_address"] or w["same_trace"] or w["same_post"])

    def test_wrong_branch_or_noninteger_address_rejected(self):
        row = self.at(48)[0]
        doc = audit._load(row["source"], row["blob"])
        ask = audit._at(doc, row["request_position"])
        for field in (True, 1, 4):
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit._field(doc, field, [row["request"][0], row["script"]], ask)
        for index in (True, -1, 1.0):
            with self.subTest(index=index), self.assertRaises(ValueError):
                audit._at(doc, row["position"][:-1] + [index])

    def test_terminal_owner_group_and_inherited_flags_are_required(self):
        samples = audit.multiple._windows(json.loads(audit.multiple._inputs()))
        sample = next(s for s in samples if s[0] == 10)
        owner = self.portfolio[10]
        window = next(w for w in owner["windows"] if w["name"] == sample[2])
        address = dict(audit._addresses())[10, sample[2]]
        for patch in (dict(group=True), dict(section="0"*64), dict(header=[0, 12, 234])):
            windows = list(self.openings)
            windows[52] = dict(windows[52], **patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._entry(owner, window, sample, address, windows, audit._load)
        terminal = next(t for t in owner["accepts"] if t["key"] == window["accept"])
        hand = deepcopy(sample[4][sample[6]])
        hand["post"][2].remove(4)
        with self.assertRaises(ValueError):
            audit._terminal(10, terminal, self.at(52)[0]["before"], hand)


if __name__ == "__main__":
    unittest.main()
