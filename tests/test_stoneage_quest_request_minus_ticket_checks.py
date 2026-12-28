"""A ticket display or an equal compact trace cannot establish a new payment."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_ticket_checks as audit


class MinusTicketChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.ops = {r["index"]: r for r in cls.doc["entries"]}
        cls.parent = audit.positions.report()
        cls.openings = audit._load(audit.positions.openings.NAME, audit.positions.openings.BLOB)
        cls.blocks = audit.frozen_catalogue()["source_event_blocks"]
        cls.tickets = audit.ticket.load_report()
        cls.prior = audit.remaining.load_report()
        cls.checks = audit._load(audit.groups.NAME, audit.groups.BLOB)

    def test_scope_and_disjoint_counts(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "1841b08ce8a096700f56a20705dc81bd50e9356f017468db3ad930727ec463ef")
        self.assertEqual(self.doc["summary"], dict(
            groups=13, sessions=269, prior_sessions=134, matched=205, repeated=80, additional=125,
            other_starts=64, other_to_target=10, additional_ends_at_target=110, additional_charged=78,
            additional_inserted=88, additional_price_change=20, additional_matching_known=0,
            repeated_matching_known=4, repeated_gold_only=5, level_checks=25, repeated_level_checks=15,
            level_target=10, no_reply_in_scope=[3, 334, 335, 336],
            displays={"33": 5, "2000": 1, "600": 1, "2800": 1}))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_display_without_a_reply_is_not_zero_cost(self):
        original = {r["index"]: r for r in self.parent["entries"]}
        for i, op in self.ops.items():
            self.assertEqual({k: op[k] for k in original[i]}, original[i])
            self.assertEqual(op["display_position"], ["scans", i, 3])
            self.assertEqual(op["display_trace"], audit.digest(self.openings["scans"][i][3]))
            self.assertFalse({"charged", "added", "gold", "post"} & op.keys())
        for i, shown in ((3, []), (334, [2000]), (335, [600]), (336, [2800])):
            op = self.ops[i]
            self.assertEqual(op["reply_comparison"], "no_record_in_scope")
            self.assertEqual(op["display"], shown)
            self.assertFalse(any(op[k] for k in ("repeated", "witnesses", "other_starts", "condition_checks")))

    def test_every_session_keeps_its_source_and_prior_record(self):
        seen = set()
        for op in self.ops.values():
            for label in ("repeated", "witnesses", "other_starts"):
                for w in op[label]:
                    _, i, _, j = w["position"]
                    source = self.tickets["windows"][i]
                    old = self.prior["windows"][i]
                    raw = source["rows"][j]
                    self.assertNotIn((i, j), seen)
                    seen.add((i, j))
                    self.assertEqual(source["path"], op["script"])
                    self.assertEqual(w["trace"], audit.digest(raw))
                    self.assertEqual(w["starts_at_target"], label != "other_starts")
                    self.assertEqual(w["ends_at_target"], w["final_section"] == op["section"])
                    self.assertEqual(w["unknown"], ["now", "end", "field17"])
                    if j < len(old["rows"]):
                        self.assertNotEqual(label, "witnesses")
                        self.assertEqual(w["prior"]["position"], w["position"])
                        self.assertNotEqual(w["prior"]["blob"], w["blob"])
                        self.assertEqual(w["prior"]["trace"], w["compact_trace"])
                        self.assertEqual(raw[0], old["rows"][j])
                    else:
                        self.assertNotEqual(label, "repeated")
                        self.assertIsNone(w["prior"])
        self.assertEqual(len(seen), 269)

    def test_paid_empty_is_a_prior_trial_with_a_different_balance(self):
        op = self.ops[2]
        self.assertEqual(op["fixture_gold"], 99)
        self.assertEqual([len(op[k]) for k in ("witnesses", "repeated", "other_starts")], [25, 8, 12])
        w, = [w for w in op["repeated"] if w["tag"] == "paid-empty"]
        self.assertEqual(w["position"], ["windows", 2, "rows", 14])
        self.assertEqual(w["differences"], ["gold"])
        self.assertEqual(w["initial"]["slots"], op["before"][0])
        self.assertEqual([w["initial"]["gold"], w["charged"], w["gold"]], [33, 33, 0])
        self.assertEqual(w["added"], [[5, 2601]])
        for w in op["repeated"]:
            if w["fault"]:
                self.assertEqual([w["charged"], w["grant"], w["outer"], w["added"]], [33, 0, 1, []])

    def test_new_charge_different_quote_and_foreign_final_owner(self):
        new = [w for op in self.ops.values() for w in op["witnesses"]]
        self.assertTrue(all(w["differences"] and "gold" in w["differences"] for w in new))
        self.assertEqual(sum(bool(w["added"]) and not w["ends_at_target"] for w in new), 10)
        self.assertEqual(sum(w["ends_at_target"] and not w["writes"] for w in new), 32)
        rows = {w["tag"]: w for w in self.ops[2]["witnesses"]}
        for step in (1, 2):
            self.assertEqual(rows[f"rise-{step}"]["prices"], [33, 36])
            self.assertEqual(rows[f"fall-{step}"]["charged"], 33)
            self.assertEqual(rows[f"gain-{step}"]["initial"]["gold"], 32)
            self.assertEqual(rows[f"gain-{step}"]["supplied_gold"], 33)
            self.assertFalse(rows[f"free-{step}"]["ends_at_target"])
            self.assertEqual(rows[f"free-{step}"]["removed"], [[5, 2521]])
        incoming = [w for w in self.ops[2]["other_starts"] if w["ends_at_target"]]
        self.assertEqual([w["tag"] for w in incoming], ["charge-1", "charge-2"])
        self.assertTrue(all(w["charged"] == 33 and not w["starts_at_target"] for w in incoming))

    def test_original_conditions_are_an_independent_denominator(self):
        seen = set()
        for op in self.ops.values():
            for c in op["condition_checks"]:
                j = c["position"][1]
                self.assertNotIn(j, seen)
                seen.add(j)
                self.assertEqual(c["trace"], audit.digest(self.checks["observations"][j]))
                self.assertEqual([c["slots"], c["gold"]], [[[5, 2521]], 36])
                self.assertEqual(c["starts_at_target"], c["level"] in (11, 12))
                self.assertFalse({"writes", "charged", "post"} & c.keys())
                self.assertEqual(bool(c["prior"]), c["level"] in (10, 11, 12))
                if c["prior"]:
                    _, i, _, key = c["prior"]["position"]
                    self.assertEqual(key, "original-"+str(c["level"]))
                    self.assertEqual(c["trace"], audit.digest(self.tickets["windows"][i]["conditions"][key]))
        self.assertEqual(seen, set(range(25)))

    def test_reject_wrong_owners_changed_display_and_shifted_prior(self):
        original = {r["index"]: r for r in self.parent["entries"]}
        with self.assertRaises(ValueError):
            audit._opening(original[2], self.blocks[original[0]["catalogue_index"]], self.openings)
        archive = deepcopy(self.openings)
        archive["scans"][334][3] = [600]
        with self.assertRaises(ValueError):
            audit._opening(original[334], self.blocks[original[334]["catalogue_index"]], archive)
        old = deepcopy(self.prior["windows"][2])
        old["rows"][14] = old["rows"][11]
        plan = list(audit.ticket.plans(self.ops[2]["script"]))[14]
        raw = self.tickets["windows"][2]["rows"][14]
        with self.assertRaises(ValueError):
            audit._session(self.ops[2], 2, 14, plan, raw, old, {})

    def test_reject_debit_based_on_starting_balance_or_reversed_callbacks(self):
        row = next(w for w in self.ops[2]["witnesses"] if w["tag"] == "gain-1")
        with self.assertRaises(ValueError):
            audit._effects(row, row["effects"], row["supplied_slots"], row["initial"]["gold"])
        with self.assertRaises(ValueError):
            audit._effects(row, list(reversed(row["effects"])), row["supplied_slots"], row["supplied_gold"])
