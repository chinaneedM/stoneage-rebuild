"""Evidence at a service boundary belongs to a position and one script."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_pet_terminals as audit


class PetTerminals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["opening"]: r for r in cls.doc["entries"]}
        cls.raw, cls.trials = audit.service.collect()
        cls.openings = audit.windows.report()["entries"]

    def test_coverage_and_distinct_identities(self):
        self.assertEqual(self.doc["summary"], dict(
            by_number={"6": 2, "31": 5}, terminals=7, sections=7, distinct_scans=2, distinct_raw_trials=3,
            distinct_reads=3, service_returns=0, other_refusals=8,
            matching_message_traces=[[0, 2, 4, 6, 8], [1, 3, 5, 7]],
            matching_empty_traces=[list(range(8)), [8]]))
        self.assertEqual(self.doc["sha256"], audit.digest({k: self.doc[k] for k in ("entries", "six", "station")}))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([r["trial"] for r in self.rows.values()], [13, 14, 15, 16, 17, 26, 27])

    def test_last_phase_only_retains_prior_returns(self):
        values, calls = Counter(), Counter()
        for row in self.rows.values():
            raw, reads = self.raw["trials"][row["trial"]]
            for scan in raw:
                calls.update(scan[2].keys())
                values.update({k: len(v) for k, v in scan[2].items()})
            self.assertEqual(row["reads_sha256"], reads)
            confirm = row["confirm"]
            self.assertEqual(confirm["prior_returns"], raw[-1][2])
            self.assertEqual(confirm["stop"], "_NPC_EventAddPet")
            self.assertFalse(confirm["service_return_observed"])
            self.assertNotIn("post", confirm)
            self.assertEqual([confirm[k] for k in ("operations", "cleared", "retired")], [[], [], []])
        self.assertEqual(calls, dict(EventFile=7, ItemFullCheck=7, ExChangeManEventCheck=21))
        self.assertEqual(values, dict(EventFile=7, ItemFullCheck=7, ExChangeManEventCheck=40))

    def test_decline_and_confirmation_fork_at_the_first_window(self):
        for row in self.rows.values():
            scans, _ = self.raw["trials"][row["trial"]]
            self.assertEqual(row["cancel"]["stop"], "return")
            self.assertEqual(row["cancel"]["replies"], [8])
            self.assertEqual(row["confirm"]["replies"], [4, 1])
            for branch in ("cancel", "confirm"):
                seq = row[branch]
                buttons = [scans[i][0] for i in seq["indices"]]
                self.assertEqual(buttons, [None, *seq["replies"]])
            self.assertEqual(set(row["cancel"]["indices"]) & set(row["confirm"]["indices"]), {0})

    def test_shared_scan_and_full_raw_trial_are_different_comparisons(self):
        for k in (2, 3, 4, 5, 6, 19):
            match = self.rows[k]["matching_positions"]
            self.assertEqual(match["opening_scan_count"], 105)
            self.assertEqual(match["opening_and_input"], [19] if k == 19 else [2, 3, 4, 5, 6])
            self.assertEqual(match["service_scan"], [13, 14, 15, 16, 17, 26, 42])
            self.assertEqual(match["service_trial"], [26] if k == 19 else [13, 14, 15, 16, 17])
        self.assertEqual(self.rows[20]["matching_positions"], dict(opening_scan_count=34,
                         opening_and_input=[20], service_scan=[27, 51], service_trial=[27]))
        self.assertEqual(len({r["witness_sha256"] for r in self.rows.values()}), 7)

    def test_omitted_quantity_remains_distinct_from_one(self):
        clauses = [r["clause"] for r in self.rows.values()]
        self.assertEqual([r["position"] for r in clauses], [132, 133, 134, 135, 136, 264, 265])
        self.assertEqual([r["catalogue"] for r in clauses], [193, 195, 197, 199, 201, 527, 528])
        self.assertEqual([r["quantity"] for r in clauses], [None]*4 + [1, 1, 1])
        self.assertEqual([r["item"] for r in clauses], [2517]*5 + [2414]*2)
        self.assertEqual([r["matching_input_slots"] for r in clauses], [[5]]*5 + [[5, 6], [5]])

    def test_same_raw_record_cannot_identify_another_station(self):
        self.assertEqual(self.raw["trials"][13], self.raw["trials"][14])
        for a, b in ((13, 14), (14, 13), (26, 42), (27, 51)):
            row = self.trials[a]
            with self.assertRaises(ValueError):
                audit.service.check_observation(row, position=b)
        with self.assertRaises(ValueError):
            audit._decision(self.openings[2], self.trials[14], 14, self.raw["trials"][14])
        with self.assertRaises(ValueError):
            audit._decision(self.openings[3], self.trials[13], 13, self.raw["trials"][13])

    def test_reject_edited_source_or_service_output(self):
        for field, bad in (("section", "wrong"), ("index", 2.0), ("group", True), ("field30", 0)):
            opening = dict(self.openings[2], **{field: bad})
            with self.assertRaises(ValueError):
                audit._decision(opening, self.trials[13], 13, self.raw["trials"][13])
        altered = deepcopy(self.openings[2])
        altered["witnesses"][0]["post"] = altered["before"]
        with self.assertRaises(ValueError):
            audit._decision(altered, self.trials[13], 13, self.raw["trials"][13])
        raw = deepcopy(self.raw["trials"][13])
        raw[0][-1][2]["EventAddPet"] = [1]
        with self.assertRaises(ValueError):
            audit._decision(self.openings[2], self.trials[13], 13, raw)
        raw = deepcopy(self.raw["trials"][13])
        raw[0][-1][2]["EventFile"] = [True]
        with self.assertRaises(ValueError):
            audit._decision(self.openings[2], self.trials[13], 13, raw)

    def test_reject_shifted_debit_declaration_even_with_equal_terms(self):
        table = list(audit.operands.by_section().values())
        rows = audit._load(audit.operands.NAME, audit.operands.BLOB)["rows"]
        self.assertEqual(table[132]["terms"], table[133]["terms"])
        with self.assertRaises(ValueError):
            audit._clause(self.openings[2], 133, table[133], rows[133])
        with self.assertRaises(ValueError):
            audit._clause(self.openings[2], 132, table[133], rows[133])
        with self.assertRaises(ValueError):
            audit._clause(self.openings[6], 136, table[136], [201, table[136]["line"], [[2517, True]]])

    def test_station_forks_have_the_same_base_but_different_owners(self):
        offers = [self.rows[i]["refusals"][0] for i in range(2, 7)]
        self.assertEqual([r["position"][-1] for r in offers], list(range(5)))
        self.assertEqual(len({r["trace"] for r in offers}), 1)
        for o in offers:
            self.assertEqual(o["basis"], "chain")
            self.assertEqual(o["recorded_replies"], [8])
            self.assertEqual(o["post"][0][-1], [10, 2517])
            self.assertEqual(o["post"][3], 31)
        self.assertEqual(self.rows[2]["before"], [[[5, 2517]], [31], [28], 1, 20])

    def test_early_offers_only_retain_headers_and_state(self):
        double, triple = self.rows[19]["refusals"]
        single, = self.rows[20]["refusals"]
        self.assertEqual([s["basis"] for s in (single, double, triple)], ["preset", "held", "preset"])
        self.assertTrue(all(s["recorded_replies"] is None for s in (single, double, triple)))
        self.assertEqual(double["post"], self.rows[19]["before"])
        self.assertEqual(single["post"], self.rows[20]["before"])
        self.assertEqual(triple["post"][0][-1], [7, 2414])

    def test_single_copy_refill_and_message_cannot_replace_confirmations(self):
        single, double = self.rows[20], self.rows[19]
        refill = self.doc["six"]["refill"]
        self.assertEqual(refill["before"], single["before"])
        self.assertEqual(refill["replies"], single["confirm"]["replies"])
        self.assertNotEqual(refill["script"], single["script"])
        self.assertEqual((refill["stop"], refill["inserted"]), ("return", [6]))
        self.assertEqual(refill["post"], double["before"])
        active, inactive, ended = self.doc["six"]["messages"]
        self.assertEqual(active["before"], double["before"])
        self.assertNotEqual(active["header"], double["opening_scan"][1])
        self.assertEqual(active["operations"], [["take", 6]])
        self.assertEqual((inactive["stop"], ended["stop"]), ("_rand", "_rand"))

    def test_message_digests_do_not_reconstruct_a_pet_grant(self):
        messages = self.doc["station"]["messages"]
        self.assertEqual(Counter(m["opening"] for m in messages), {2: 2, 3: 2, 4: 2, 5: 2, 6: 1})
        for m in messages:
            self.assertEqual(m["before"][1:3], [[], [28, 31]])
            self.assertEqual(m["accept_del"], [1])
            self.assertEqual(m["ordinal"], 1)
        self.assertEqual(messages[0]["trace"], messages[8]["trace"])
        self.assertNotEqual(messages[0]["roster"], messages[8]["roster"])
        self.assertEqual(messages[8]["before"][0], [])
        self.assertEqual(messages[0]["before"][0], [[5, 2518]])

    def test_revisit_summaries_keep_the_pair_digest(self):
        normal, factory, insert, full = self.doc["station"]["pair_summaries"]
        self.assertEqual(factory["same_columns"], [4, 5])
        self.assertEqual(factory["first"], insert["first"])
        self.assertEqual(factory["again"], insert["again"])
        self.assertNotEqual(factory["pair_sha256"], insert["pair_sha256"])
        self.assertEqual((normal["first"][1], normal["again"][1]), ([10], []))
        self.assertEqual((insert["first"][1], insert["again"][1]), ([], [10]))
        self.assertEqual(full["again"][2][1], [])

    def test_filters_select_whole_trials_with_separate_comparisons(self):
        d = audit.report(opening=6)
        self.assertEqual(d, audit.report(trial=17))
        self.assertNotIn("six", d)
        self.assertEqual(len(d["station"]["messages"]), 1)
        self.assertEqual(d["entries"], [self.rows[6]])
        self.assertEqual(d["scope_sha256"], self.doc["sha256"])
        self.assertEqual(d["sha256"], audit.digest({k: d[k] for k in ("entries", "station")}))
        self.assertEqual(audit.report(number=6)["summary"]["terminals"], 2)
        self.assertNotIn("station", audit.report(opening=20))
        self.assertEqual(audit.report(number=31)["summary"]["other_refusals"], 5)
        d["entries"][0]["confirm"].clear()
        self.assertEqual(audit.report(opening=6)["entries"], [self.rows[6]])

    def test_filters_are_typed_and_do_not_expand_to_peers(self):
        for kw in (dict(number=2), dict(number=6.0), dict(opening=22), dict(opening=True),
                   dict(trial=42), dict(trial=51), dict(number=6, trial=26)):
            with self.assertRaises(ValueError):
                audit.report(**kw)


if __name__ == "__main__":
    unittest.main()
