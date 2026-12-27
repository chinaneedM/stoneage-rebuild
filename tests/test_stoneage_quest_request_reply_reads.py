"""Receipt-only checks. Synthetic phases exercise serialization, never playback."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_probe as probe
from tools import stoneage_quest_request_reply_reads as audit
from tools.stoneage_quest_request_delivery_evidence import _same


class ReplyReads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {e["index"]: e for e in cls.doc["entries"]}
        cls.other = cls.doc["independent_openings"]

    def test_counts_keep_positions_and_trace_identities_separate(self):
        doc = audit.report(single=True)
        self.assertEqual(doc["summary"], dict(inputs=16, single_inputs=16, single_positions=25,
                         single_by_field=dict(level=5, slots=3, end=6, field17=1, field30=1),
                         positions=25, distinct_traces=21, missing_read_logs=25,
                         expected_comparisons=41, independent_openings=91, same_opening=[38]))
        summary = self.doc["summary"]
        self.assertEqual((summary["inputs"], summary["positions"], summary["distinct_traces"]), (23, 55, 42))
        self.assertEqual(summary["missing_read_logs"], 55)
        self.assertEqual(self.doc["sha256"], audit.digest([list(self.rows.values()), self.other]))
        self.assertEqual(sum(len(e["opening"]["order"]) for e in self.rows.values()), 117)
        self.assertEqual(sum(len(e["opening"]["order"]) for e in doc["entries"]), 71)

    def test_no_comparison_supplements_the_original_outcomes(self):
        table = audit.gaps.outcomes.report()
        self.assertEqual(table["summary"]["returned"], 93)
        self.assertEqual(table["summary"]["outcomes"]["opening_only"], 72)
        for i, e in self.rows.items():
            self.assertEqual(e["status"], "opening_only")
            self.assertEqual(table["entries"][i]["witnesses"], [])
            self.assertTrue(all(c["reads"] is None for c in e["comparisons"]))
        self.assertEqual(audit.gaps.report()["sha256"], self.doc["replies_sha256"])

    def test_level_and_flag_values_are_carried_without_a_matching_reference(self):
        for i in (8, 10, 11, 12, 57):
            for c in self.rows[i]["comparisons"]:
                self.assertEqual(c["references"]["level"]["status"], "not_listed")
                self.assertEqual(c["differences"]["level"], c["effects"]["post"][3])
        for i in (32, 36, 38, 39, 40, 41):
            for c in self.rows[i]["comparisons"]:
                ref = c["references"]["end"]
                self.assertEqual(ref["status"], "not_listed")
                self.assertLessEqual(set(ref["changed_values"]), set(c["effects"]["post"][2]))
        self.assertEqual(self.rows[32]["opening"]["checked"]["0"]["terms"]["ENDEV"], [20])
        self.assertEqual(self.rows[32]["comparisons"][0]["references"]["end"]["changed_values"], [22])

    def test_scan_is_not_divided_into_equal_halves_or_merged_by_path(self):
        self.assertEqual(self.rows[10]["opening"]["order"], [0, 1, 2, 4, 5, 6, 0, 1, 2, 3, 4, 5, 6])
        self.assertEqual(self.rows[39]["opening"]["groups"], [-1, 1, -1, 1])
        self.assertEqual(self.rows[40]["opening"]["groups"], [-1, 2, -1, 2])
        for i in (57, 58):
            self.assertIsNone(self.rows[i]["opening"]["checked"]["0"]["terms"])
        self.assertNotIn("LV", self.rows[57]["opening"]["checked"]["0"]["keywords"])

    def test_item_reference_and_physical_removal_are_different(self):
        main, doubled = self.rows[24]["comparisons"]
        self.assertEqual(main["references"]["slots"]["status"], "item_id_only")
        self.assertEqual(self.rows[24]["debit"]["terms"], [[2425, None], [2424, None]])
        self.assertEqual(main["effects"]["removed"], [[6, 2425], [7, 2424]])
        self.assertEqual(doubled["effects"]["removed"], [[6, 2425], [8, 2425], [7, 2424], [9, 2424]])
        self.assertEqual(self.rows[57]["comparisons"][0]["effects"]["removed"],
                         [[5, 2428], [6, 2429], [7, 2430]])
        self.assertIn([2431, None], self.rows[57]["debit"]["terms"])

    def test_same_script_does_not_move_the_hand_in_back_to_slot_five(self):
        for i, slot, item in ((59, 7, 2604), (60, 6, 2605)):
            c, = self.rows[i]["comparisons"]
            self.assertEqual(self.rows[i]["before"][0], [[5, 2603]])
            self.assertEqual(c["effects"]["removed"], [[slot, 2603]])
            self.assertEqual(c["effects"]["inserted"], [[slot, item]])
            self.assertEqual((c["effects"]["phase"], c["replies"]), (3, [32, 4, 1]))
        self.assertNotIn(61, self.rows)

    def test_explicit_field_write_cannot_be_counted_as_a_read(self):
        c, = self.rows[58]["comparisons"]
        self.assertEqual(c["differences"], {"field17": 21})
        self.assertEqual(c["effects"]["state_writes"][-1], ["field17", 22])
        self.assertEqual(c["effects"]["post"][4], 22)
        self.assertEqual(c["references"]["field17"]["status"], "unmapped")
        self.assertIsNone(c["reads"])

    def test_the_same_checksum_cannot_rebind_a_different_field30_control(self):
        e = self.rows[47]
        a, b, cross = e["comparisons"]
        self.assertEqual(e["field30"], 2)
        self.assertEqual({a["trace"], b["trace"], cross["trace"]}, {a["trace"]})
        self.assertEqual([c["differences"]["field30"] for c in (a, b, cross)], [1, 8, 1])
        self.assertTrue(all(c["references"]["field30"]["referenced_in"] == [0] for c in (a, b, cross)))
        original, = audit.gaps.report(index=47)["entries"]
        c = original["comparisons"][0]
        sample = next(s for s in audit.sources.observations() if s[2] == b["position"])
        with self.assertRaisesRegex(ValueError, "owner"):
            audit._comparison(original, c, sample, e["opening"], e["debit"])
        changed = list(sample)
        changed[2] = a["position"]
        with self.assertRaisesRegex(ValueError, "input"):
            audit._comparison(original, c, changed, e["opening"], e["debit"])

    def test_same_stop_can_have_a_positive_or_negative_read(self):
        selected = [c for c in self.other if 47 in c["indices"]]
        flags = [c for c in selected if c["source"] == audit.controls.conditions.NAME]
        self.assertEqual([c["position"][1] for c in flags], list(range(210, 217)))
        self.assertEqual([c["reading"]["field30"] for c in flags], [True, False, True, True, False, True, True])
        self.assertEqual([c["reading"]["stop"] for c in flags[1:3]], ["_rand", "_rand"])
        self.assertEqual(flags[0]["field30"], flags[1]["field30"])
        self.assertTrue(all(c["same_opening"] == [] for c in selected))
        branches = [c for c in selected if c["source"] == audit.sources.branches.NAME]
        self.assertEqual(len(branches), 18)
        self.assertTrue(all(c["header"] is None or c["header"][-1] in (234, 237) for c in branches))
        self.assertEqual(sum(c["reading"]["stop"] == "_rand" for c in branches), 4)

    def test_other_openings_cannot_lend_a_read_log_to_a_reply(self):
        self.assertEqual(len(self.other), 186)
        self.assertEqual(len({(c["source"], tuple(c["position"])) for c in self.other}), 186)
        exact, = [c for c in self.other if c["same_opening"]]
        self.assertEqual((exact["position"], exact["same_opening"]), (["scans", 225], [38]))
        self.assertIn("batch_flag_digest", exact["reading"])
        self.assertNotIn("flags", exact["reading"])
        self.assertEqual(sum("flags" in c["reading"] for c in self.other), 43)
        self.assertEqual(sum(len(c["indices"]) == 2 for c in self.other), 10)
        expected = self.rows[47]["expectations"]
        self.assertEqual(len(expected), 41)
        self.assertTrue(all(c["fields"] == [[], [], []] and c["field30"] != 2 for c in expected))

    def test_no_change_is_not_a_missing_reply(self):
        rows = self.rows[51]["comparisons"]
        unchanged, = [c for c in rows if c["effects"]["phase"] is None]
        self.assertEqual(unchanged["position"], ["observations", "loaded", "13", 6])
        self.assertEqual(unchanged["effects"]["inserted"], [])
        self.assertEqual(unchanged["replies"], [4, 1, 1])

    def test_filters_keep_foreign_indices_out_and_return_detached_values(self):
        doc = audit.report(index=59)
        self.assertEqual(doc["scope_sha256"], audit.ROWS_SHA256)
        self.assertEqual(doc["sha256"], audit.digest([doc["entries"], doc["independent_openings"]]))
        self.assertTrue(all(c["indices"] == [59] for c in doc["independent_openings"]))
        doc["entries"][0]["comparisons"].clear()
        self.assertEqual(audit.report(index=59)["entries"], [self.rows[59]])
        self.assertEqual([e["index"] for e in audit.report(number=27)["entries"]], [11, 12])
        for options in (dict(index=8.0), dict(single=1), dict(index=True), dict(index=65),
                        dict(index=53), dict(index=47, single=True), dict(number=21, index=36)):
            with self.assertRaises(ValueError):
                audit.report(**options)

    def test_nonempty_mutations_need_a_phase_and_an_ordered_operation_log(self):
        e = self.rows[58]
        c, = e["comparisons"]
        sample = next(s for s in audit.sources.observations() if s[2] == c["position"])
        before, raw = sample[3], sample[5]
        phase, ops = raw["changes"][0]
        for change in ([None, ops], [True, ops], [phase, ops + [["clear", True]]],
                       [phase, [op for op in ops if op != ["create"]]], [phase, ops[::-1]]):
            with self.assertRaises(ValueError):
                audit._effects(before, dict(raw, changes=[change]), e["debit"])

    def test_different_evidence_schema_or_post_state_requires_review(self):
        e = self.rows[58]
        c, = e["comparisons"]
        sample = next(s for s in audit.sources.observations() if s[2] == c["position"])
        before, raw = sample[3], sample[5]
        self.assertEqual(audit._effects(before, raw, e["debit"]), c["effects"])
        for patch in ({"reads": []}, {"fields": []}, {"cleared": [7]},
                      {"changes": []}, {"post": [*raw["post"][:4], 21]}):
            with self.assertRaises(ValueError):
                audit._effects(before, dict(raw, **patch), e["debit"])


class CompactReadProjection(unittest.TestCase):
    """Artificial numeric rows test formatting and branch isolation only."""

    def setUp(self):
        def phase(response, header):
            return dict(response=response, header=header, checks=[0], returns={"ExChangeManEventCheck": [1]},
                        reads=[], fields=[], stop="return", ops=[], state=[], cleared=[], requested=[], inserted=[])
        self.trace = dict(phases=[phase(None, [0, 12, 235]), phase(4, [0, 1, 430]), phase(1, None)],
                          cancel=phase(8, None))
        self.trace["phases"][0].update(fields=[8, 30], reads=[["end", 1, 0], ["end", 1, 0]])
        self.trace["cancel"].update(fields=[17], reads=[["now", 1, 1]])

    def test_legacy_and_field_views_remain_separate(self):
        basic = probe.compact(self.trace)
        self.assertNotIn("read_pages", basic)
        self.assertNotIn("fields", basic)
        fields = [p["fields"] for p in self.trace["phases"]]
        self.assertTrue(_same(probe.compact(self.trace, reads="fields"), dict(basic, fields=fields)))
        detailed = probe.compact(self.trace, reads="pages")
        pages = detailed.pop("read_pages")
        self.assertTrue(_same(detailed, basic))
        self.assertEqual([p["fields"] for p in pages["phases"]], fields)
        self.assertEqual([p["response"] for p in pages["phases"]], [None, 4, 1])
        self.assertEqual(pages["cancel"]["response"], 8)
        self.assertEqual(pages["cancel"]["fields"], [17])
        self.assertEqual(pages["cancel"]["flag_reads"], [["now", 1, 1]])

    def test_omitted_empty_and_repeated_streams_remain_distinct(self):
        del self.trace["phases"][1]["reads"]
        del self.trace["phases"][1]["fields"]
        self.trace["cancel"] = None
        reads = probe.compact(self.trace, reads="pages")["read_pages"]
        first, second, last = reads["phases"]
        self.assertEqual(first["flag_reads"], [["end", 1, 0], ["end", 1, 0]])
        self.assertEqual([second["fields"], second["flag_reads"]], [None, None])
        self.assertEqual([last["fields"], last["flag_reads"]], [[], []])
        self.assertIsNone(reads["cancel"])
        self.assertTrue(all(p["slot_reads"] is None for p in reads["phases"]))

    def test_preserves_order_and_owns_each_stream(self):
        saved = deepcopy(self.trace)
        reads = probe.compact(self.trace, reads="pages")["read_pages"]
        reads["phases"][0]["flag_reads"][0][2] = 1
        reads["phases"][0]["fields"].clear()
        reads["cancel"]["groups"].append(2)
        self.assertEqual(self.trace, saved)

    def test_check_order_and_decline_validation_are_type_strict(self):
        for patch in ({"checks": [False]}, {"returns": {"ExChangeManEventCheck": [True]}},
                      {"response": True}, {"response": None}, {"checks": []}):
            trace = deepcopy(self.trace)
            trace["phases"][1].update(patch)
            with self.assertRaises(ValueError):
                probe.compact(trace, reads="pages")
        for patch in ({"response": 8.0}, {"checks": []}, {"header": [0, 1, 430]},
                      {"ops": [["clear", 1]]}, {"cleared": [5]}, {"inserted": [6]}):
            trace = deepcopy(self.trace)
            trace["cancel"].update(patch)
            with self.assertRaises(ValueError):
                probe.compact(trace, reads="pages")
        self.trace["phases"][0]["fields"] = [False, True]
        with self.assertRaises(ValueError):
            probe.compact(self.trace, reads="fields")

    def test_invalid_streams_do_not_become_negative_observations(self):
        for patch in ({"fields": [8, True]}, {"fields": [30, 8]}, {"fields": [8, 8]},
                      {"reads": [["now", 1, False]]}, {"reads": [["end", True, 0]]},
                      {"reads": [["end", 1, 2]]}, {"reads": [["unknown", 1, 0]]}):
            trace = deepcopy(self.trace)
            trace["phases"][0].update(patch)
            with self.assertRaises(ValueError):
                probe.compact(trace, reads="pages")
        with self.assertRaises(ValueError):
            probe.compact(self.trace, reads="all")
        self.trace["cancel"]["response"] = 4
        with self.assertRaises(ValueError):
            probe.compact(self.trace, reads="pages")


if __name__ == "__main__":
    unittest.main()
