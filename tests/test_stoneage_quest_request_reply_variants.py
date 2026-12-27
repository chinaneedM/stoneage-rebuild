"""Check source locations, input equivalence and failure attribution on saved numbers."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import unittest

from tools import stoneage_quest_request_reply_variants as audit


class ReplyVariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {e["index"]: e for e in cls.doc["entries"]}
        cls.openings = {e["index"]: e for e in audit.gaps.report()["entries"] if e["index"] in cls.rows}

    def contacts(self, index, category):
        return [c for c in self.rows[index]["positions"] if c["category"] == category]

    def original(self, c):
        row = json.loads((Path("research/recovered") / c["source"]).read_text(encoding="utf-8"))
        for key in c["position"]:
            row = row[key]
        self.assertEqual(audit.digest(row), c["trace"])
        return row

    def test_census_keeps_all_comparisons_in_their_own_opening(self):
        s = self.doc["summary"]
        self.assertEqual((s["inputs"], s["positions"], s["nearest"]), (23, 150, 55))
        self.assertEqual(s["by_category"], dict(ordinary=92, fault=46, drift=10, retry=2))
        self.assertEqual(s["ordinary"], dict(effect=89, unchanged=2, one_free_slot=1))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        for index, e in self.rows.items():
            opening = self.openings[index]
            self.assertEqual(e["status"], "opening_only")
            self.assertEqual(opening["witnesses"], [])
            self.assertEqual(e["target_before"], [*opening["before"], opening["field30"]])
            for c, ref in zip(e["positions"], opening["comparisons"], strict=True):
                self.assertEqual(audit._key(c), audit._key(ref))
                self.assertEqual(c["trace"], ref["trace"])
                self.assertNotEqual(c["before"], [*opening["before"], opening["field30"]])
        self.assertEqual(audit.gaps.outcomes.report()["summary"]["outcomes"]["opening_only"], 72)

    def test_all_baselines_are_local_and_keep_tied_positions(self):
        for e in self.rows.values():
            for c in e["positions"]:
                if c["category"] == "ordinary":
                    self.assertNotIn("baselines", c)
                    continue
                expected = [i for i, b in enumerate(e["positions"]) if b["category"] == "ordinary"
                            and audit._same(c["before"], b["before"])]
                self.assertTrue(expected)
                self.assertEqual(c["baselines"], expected)
                self.assertEqual(len({e["positions"][i]["trace"] for i in expected}), 1)
        faults = [c for i in self.rows for c in self.contacts(i, "fault")]
        self.assertEqual(Counter(len(c["baselines"]) for c in faults), {1: 38, 2: 2, 4: 6})
        self.assertEqual(sum(len(c["baselines"]) for c in faults if c["different_decline"]), 48)

    def test_same_digest_does_not_ignore_field30_or_an_extra_active_number(self):
        ordinary = self.contacts(47, "ordinary")
        self.assertEqual(len({c["trace"] for c in ordinary[:3]}), 1)
        self.assertEqual([c["before"][-1] for c in ordinary[:3]], [1, 8, 1])
        self.assertEqual(ordinary[3]["before"][1], [2, 6])
        for c in self.contacts(47, "fault"):
            self.assertEqual(c["baselines"], [0, 2])

    def test_fault_totals_count_once_per_trial(self):
        self.assertEqual(self.doc["summary"]["fault"],
                         dict(by_operation=dict(factory=23, insert=23), distinct_inputs=22,
                              matched_positions=32, links=66, different_decline=28, with_removals=40,
                              cleared_slots=92, missing_inserts=48, not_attempted=2, with_inserts=2,
                              own_end_added=44, end_flags_added=46, field17_changed=10))
        pairs = {}
        for i in self.rows:
            for c in self.contacts(i, "fault"):
                key = (i, audit.serialize(c["before"]), c["detail"]["attempt"])
                pairs.setdefault(key, {})[c["detail"]["failure"]] = c
        self.assertEqual(len(pairs), 23)
        for pair in pairs.values():
            self.assertEqual(pair["factory"]["post"], pair["insert"]["post"])
            self.assertNotEqual(pair["factory"]["changes"], pair["insert"]["changes"])

    def test_completion_count_is_distinct_from_number_of_written_flags(self):
        for c in self.contacts(39, "fault"):
            self.assertEqual(c["post"][1:3], [[46], [4, 39]])
            self.assertEqual(c["detail"]["new_end"], [])
            self.assertEqual(c["cleared"], [5, 6])
        for c in self.contacts(52, "fault"):
            self.assertEqual(c["detail"]["new_end"], [10, 12])

    def test_one_free_slot_is_an_ordinary_capacity_trial(self):
        pad = {c["position"][-1]: c for c in self.contacts(15, "ordinary")}
        zero, one, two = (pad[f"4_space_{i}"] for i in range(3))
        self.assertEqual(zero["before"][:5], zero["post"])
        self.assertEqual(one["ordinary_status"], "one_free_slot")
        self.assertEqual(one["requested"], [2467, 2484])
        self.assertEqual(one["inserted"], [19])
        self.assertEqual(one["post"][0][-1], [19, 2467])
        self.assertEqual(one["post"][2], [18, 19])
        self.assertEqual(two["post"][0][-2:], [[18, 2467], [19, 2484]])
        for field, replacement in (("inserted", [18]), ("changes", []), ("cleared", [5])):
            with self.assertRaises(ValueError):
                audit._normal(self.rows[15], one, one["before"],
                              dict(self.original(one), **{field: replacement}), None)

    def test_first_failure_prevents_second_attempt_and_second_failure_keeps_first_item(self):
        faults = self.contacts(15, "fault")
        self.assertEqual(len(faults), 4)
        for c in faults:
            detail = c["detail"]
            if detail["attempt"] == 1:
                self.assertEqual(detail["not_attempted"], [2484])
                self.assertEqual(detail["missing_slots"], [6, 7])
                self.assertEqual(c["inserted"], [])
            else:
                self.assertEqual(detail["not_attempted"], [])
                self.assertEqual(detail["missing_slots"], [7])
                self.assertEqual(c["post"][0][-1], [6, 2467])
            self.assertEqual(detail["new_end"], [18])

    def test_failure_operation_order_and_flags_are_binding(self):
        c = next(c for c in self.contacts(15, "fault") if c["control"] == "insert_2")
        normal = self.original(self.rows[15]["positions"][c["baselines"][0]])
        row = self.original(c)
        for label in ("factory_2", "insert_1", "insert_3", "insert_"):
            with self.assertRaises(ValueError):
                audit._fault(label, c["before"], normal, row)
        for field, value in (("post", normal["post"]), ("inserted", [7]), ("cleared", [5]),
                             ("changes", [[2, row["changes"][0][1][:-1]]])):
            with self.assertRaises(ValueError):
                audit._fault("insert_2", c["before"], normal, dict(row, **{field: value}))

    def test_seven_physical_layouts_instead_of_one_item_multiset(self):
        faults = self.contacts(57, "fault")
        self.assertEqual(len(faults), 14)
        self.assertEqual(len({audit.serialize(c["before"][0]) for c in faults}), 7)
        for c in faults:
            b, = [self.rows[57]["positions"][i] for i in c["baselines"]]
            if c["source"] == audit.sources.collection.NAME:
                self.assertEqual(b["position"][-2:], ["matrix", "15"])
                self.assertEqual(c["cleared"], [6, 7, 8, 5])
            else:
                self.assertEqual(b["position"][1:3], [c["position"][1], "complete"])
                self.assertEqual(c["cleared"][-1], 8)
            self.assertEqual([dict(c["before"][0])[s] for s in c["cleared"]], [2428, 2429, 2430, 2431])

    def test_mid_dialogue_replacement_is_not_a_recorded_removal(self):
        self.assertEqual(self.doc["summary"]["drift"],
                         dict(by_reply={"1": 3, "2": 5, "3": 2}, switched=5, lost=2, with_removals=3))
        for index in (24, 58, 59, 60):
            for c in self.contacts(index, "drift"):
                d = c["detail"]
                if d["reselection"]:
                    self.assertEqual(c["changes"], [])
                    self.assertEqual(d["removed"], [])
                    self.assertEqual(c["post"], [d["replacement"], *c["before"][1:5]])
                else:
                    self.assertEqual([s for s, _ in d["removed"]], c["cleared"])
                    self.assertEqual(len(d["removed"]), 3 if index == 24 else 2)
        for i in (59, 60):
            c, = self.contacts(i, "drift")
            self.assertEqual(c["detail"]["replace_before_reply"], 3)
            self.assertEqual(c["detail"]["selected"], [5, 1])
            self.assertIn(None, self.original(c)["selected"][1:3])

    def test_matching_traces_have_different_replacement_times(self):
        double = [c for c in self.contacts(58, "drift") if c["detail"]["removed"]]
        self.assertEqual(len({c["trace"] for c in double}), 1)
        self.assertEqual([c["detail"]["replace_before_reply"] for c in double], [1, 2])
        self.assertEqual(double[0]["detail"]["removed"], [[5, 2736], [6, 2736]])
        self.assertNotEqual(double[0]["position"], double[1]["position"])

    def test_replacements_cannot_change_their_tagged_phase_or_borrow_an_earlier_effect(self):
        c = next(c for c in self.contacts(58, "drift") if c["position"][-1] == "42-double-1")
        check = next(v for s, p, v in audit._drift_cases() if (s, p) == audit._key(c))
        normal = self.original(self.rows[58]["positions"][c["baselines"][0]])
        row = self.original(c)
        e = self.rows[58]
        debit = audit.reads.debit.by_section()[e["script"], e["ordinal"]]
        for phase in (2, True):
            with self.assertRaises(ValueError):
                audit._drift(e, replace(check, drift=(phase, check.drift[1])), c["before"], normal, row, debit)
        for field, value in (("changes", [[1, row["changes"][0][1]]]), ("replies", [4, 8])):
            with self.assertRaises(ValueError):
                audit._drift(e, check, c["before"], normal, dict(row, **{field: value}), debit)

    def test_retry_only_attests_recovery_of_41(self):
        chains = self.contacts(58, "retry")
        self.assertEqual(len(chains), 2)
        self.assertEqual(chains[0]["trace"], chains[1]["trace"])
        for c in chains:
            history = c["history"]
            fault = c["position"][-1].split("-")[1]
            self.assertEqual([r["position"][-1] for r in history],
                             [f"{tag}-{fault}" for tag in ("41", "reissue", "retry", "finish")])
            self.assertEqual([r["inserted"] for r in history], [[], [], [5], [5]])
            self.assertEqual([r["post"] for r in history[:-1]], [r["before"] for r in history[1:]])
            self.assertEqual(history[2]["post"], c["before"][:5])
            self.assertEqual(c["post"][0], [[5, 2735]])
        for c in self.contacts(58, "fault"):
            self.assertNotIn("history", c)
            self.assertEqual(c["post"], [[], [], [4, 41, 42], 1, 22])

    def test_retry_chain_rejects_other_paths_changes_or_spliced_failures(self):
        src = audit.sources.routes
        groups = [list(g) for g in src.interlock.checks() if len(g) == 4]
        group, other = groups
        controls = src.load_report()["observation"]["interlock"]["controls"]
        last = controls[group[-1].tag]
        for index, change in ((0, replace(group[0], path=src.interlock.FIRST)),
                              (2, replace(group[2], drift=(1, ()))), (1, other[1])):
            altered = group.copy()
            altered[index] = change
            with self.assertRaises(ValueError):
                audit._history(altered, controls, last)
        for key, value in (("requested", [2735]), ("post", last["post"]), ("replies", [8])):
            altered = deepcopy(controls)
            altered[group[1].tag][key] = value
            with self.assertRaises(ValueError):
                audit._history(group, altered, last)

    def test_source_rejects_an_identical_digest_at_another_position_and_bool_field(self):
        e = self.openings[47]
        c = e["comparisons"][0]
        sample = next(s for s in audit.sources.observations() if (s[1].NAME, tuple(s[2])) == audit._key(c))
        for replacement in (dict(c, position=e["comparisons"][2]["position"]), dict(c, kind="expectation"),
                            dict(c, differences={"field30": True}), dict(c, category="fault")):
            with self.assertRaises(ValueError):
                audit._source(e, replacement, sample)

    def test_missing_baseline_and_duplicate_position_fail(self):
        e = deepcopy(self.openings[47])
        e["comparisons"] = [c for c in e["comparisons"] if c["category"] == "fault"]
        with self.assertRaisesRegex(ValueError, "no ordinary reply"):
            list(audit._audit([e]))
        with self.assertRaisesRegex(ValueError, "duplicate comparison"):
            list(audit._audit([e, e]))

    def test_filter_is_typed_and_positions_are_detached(self):
        only = audit.report(index=58)
        self.assertEqual(only, audit.report(number=42))
        self.assertEqual(only["scope_sha256"], self.doc["sha256"])
        self.assertEqual(only["sha256"], audit.digest(only["entries"]))
        only["entries"][0]["positions"].clear()
        self.assertEqual(audit.report(index=58)["entries"][0], self.rows[58])
        for query in (dict(index=58, number=42), dict(index=58.0), dict(index=31), dict(number=True)):
            with self.assertRaises(ValueError):
                audit.report(**query)


if __name__ == "__main__":
    unittest.main()
