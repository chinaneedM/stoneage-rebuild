"""Address and attribution checks on the public exception projections."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_exception_links as audit


class MinusExceptionLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.receipt, cls.trials = audit.timed.collect()
        cls.repeats = audit._load(audit.revisits.NAME, audit.revisits.BLOB)["checks"]

    def test_exception_denominators_and_sources(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"], "90cc8fca7fd2241da448b4da01fb0dd610ac16bfd056727ab96b90580ad0b2e2")
        self.assertEqual(self.doc["summary"], dict(
            sections=15, counts=dict(malformed=1, prior_dr=5, time_stop=9),
            level_checks=25, earlier_levels=15, level_hits=15, unresolved_dr=15,
            sessions=65, repeated_sessions=45, to_exception=10, from_exception=10,
            exception_inserts=45, exception_charges=0, time_trials=234, patterns=90, phases=333,
            outcomes=dict(cancelled=9, credit_without_debit=27, fallback=36, no_selection=18, opened=144),
            confirmation_without_selection=18, revisits=72, pair_digests=72, distinct_retained_pairs=36,
            revisit_outcomes=dict(cancelled=9, expired=9, now_full=9, retry=18, second_grant=27),
            first_insertions=54, again_insertions=45, comparisons={"341": 3, "342": 4, "343": 2},
            slots={"19": 9, "7": 90, "8": 27}, insertion_checks=126, matching_inputs=0))
        self.assertFalse(any(self.doc["limits"].values()))
        parent = audit.exceptions.report()["entries"]
        for i, (raw, r) in enumerate(zip(parent, self.rows, strict=True)):
            self.assertEqual([i, ["entries", i], audit.digest(raw)], [r["index"], r["position"], r["trace"]])
            self.assertEqual({k: r[k] for k in raw}, raw)

    def test_ticket_controls_and_confirmation_ownership(self):
        self.assertEqual([r["minus_index"] for r in self.rows[:5]], [0, 2, 4, 6, 8])
        for r in self.rows[:5]:
            self.assertEqual(r["unresolved_groups"], [2, 3, 4])
            checks = r["condition_checks"]
            self.assertEqual([c["selected"] for c in checks], [[0, 1]]*3 + [[2, 1]]*2)
            self.assertEqual([c["level"] for c in checks if c["prior"]], [10, 11, 12])
            self.assertEqual([s["position"][-1] for s in r["sessions"] if s["prior"]], list(range(9)))
            for s in r["sessions"]:
                self.assertEqual(s["final_section"], r["section"] if s["ends_at_exception"] else r["minus_section"])
                self.assertEqual(s["charged"], 0 if s["ends_at_exception"] else 33)
                self.assertEqual(s["unknown"], ["now", "end", "field17"])
            self.assertEqual([s["change_at"] for s in r["sessions"][9:]], [1, 1, 2, 2])

    def test_reject_relabelled_tickets_and_different_defect(self):
        op = audit.tickets.report()["entries"][0]
        swap = deepcopy(op)
        swap["condition_checks"][:2] = reversed(swap["condition_checks"][:2])
        with self.assertRaises(ValueError):
            audit._ticket(self.rows[0], swap)
        next(s for s in op["witnesses"] if s["tag"] == "free-2")["final_section"] = op["section"]
        with self.assertRaises(ValueError):
            audit._ticket(self.rows[0], op)
        self.assertEqual(self.rows[5]["defect"]["position"], ["entries", 4])
        self.assertFalse({"selected", "trials", "sessions", "post"} & self.rows[5].keys())
        wrong = deepcopy(self.rows[5]["defect"])
        wrong["defects"][0][1] = True
        with self.assertRaises(ValueError):
            audit._irregular(self.rows[5], wrong)

    def test_stopped_scans_remain_distinct_from_clock_controls(self):
        for i, r in enumerate(self.rows[6:]):
            self.assertEqual(r["clock"]["headers"], [])
            self.assertEqual(r["clock"]["returns"], [-1]*i)
            self.assertEqual([t["position"] for t in r["trials"]], [["indices", i*26+j] for j in range(26)])
            for t in r["trials"]:
                p = self.receipt["indices"][t["position"][1]]
                self.assertEqual(t["pattern_position"], ["patterns", p])
                self.assertEqual(t["pattern_trace"], audit.digest(self.receipt["patterns"][p]))
            controls = {t["case"]: t for t in r["trials"][20:]}
            for tag in ("expires_first", "reopens"):
                self.assertEqual(controls[tag]["headers"][1], [0, 1, 430])
                self.assertIsNone(controls[tag]["selections"][1])
            self.assertEqual(controls["expires_first"]["inserted"], [])
            self.assertEqual(controls["reopens"]["inserted"], [7])
            self.assertEqual(controls["reopens"]["cleared"], [])
            self.assertEqual(controls["reopens"]["final_returns"]["AcceptDel"], [1])

    def test_equal_patterns_cannot_exchange_offsets(self):
        self.assertEqual(self.receipt["indices"][0], self.receipt["indices"][10])
        with self.assertRaises(ValueError):
            audit._trial(self.rows[6], self.receipt, self.trials[10], 0, "open", ((8, None),))
        with self.assertRaises(ValueError):
            audit._trial(self.rows[6], self.receipt, self.trials[26], 0, "open", ((8, None),))

    def test_revisits_keep_digests_and_carried_slots(self):
        for i, r in enumerate(self.rows[6:]):
            for j, w in enumerate(r["revisits"]):
                n = 45+8*i+j
                self.assertEqual(w["position"], ["checks", n])
                self.assertEqual(w["trace"], audit.digest(self.repeats[n]))
                self.assertEqual(w["pair_sha256"], self.repeats[n][1])
                self.assertEqual(w["first_trial"], ["indices", i*26+21])
                self.assertEqual(self.trials[w["again_trial"][1]]["case"], w["second_plan"])
                first = w["first"]["post"][0]
                self.assertEqual(w["again"]["post"][0][:len(first)], first)
            factory, insert, last = r["revisits"][5:]
            self.assertEqual(factory["retained_trace"], insert["retained_trace"])
            self.assertNotEqual(factory["pair_sha256"], insert["pair_sha256"])
            self.assertEqual([factory["first"]["retired"], insert["first"]["retired"]], [0, 1])
            self.assertEqual([last["first"]["inserted"], last["again"]["inserted"]], [[19], []])

    def test_reject_swapped_pair_even_with_same_retained_state(self):
        case = list(audit.revisits._timed_cases())[5]
        wrong = deepcopy(self.repeats[50])
        wrong[1] = self.repeats[51][1]
        self.assertEqual(wrong[2:], self.repeats[51][2:])
        with self.assertRaises(ValueError):
            audit._repeat(self.rows[6], {}, case, wrong, 5)

    def test_product_identity_cannot_supply_a_contact(self):
        earlier = {r["index"]: r for r in audit.remaining.report()["entries"]}
        for r in self.rows[6:]:
            cmp = r["comparison"]
            self.assertEqual(cmp["insertions"], 14)
            self.assertEqual(cmp["before"][0], [[5, r["credit"]]])
            self.assertEqual(cmp["differences"], ["slots"])
            self.assertEqual(cmp["matching_inputs"], 0)
            self.assertEqual(cmp["baseline"], earlier[cmp["index"]]["baseline"])
        with self.assertRaises(ValueError):
            audit._comparison(self.rows[6], earlier[341])
        target = earlier[343]
        target["witnesses"][1]["input"]["slots"] = self.rows[6]["trials"][21]["post"][0]
        with self.assertRaises(ValueError):
            audit._comparison(self.rows[6], target)
