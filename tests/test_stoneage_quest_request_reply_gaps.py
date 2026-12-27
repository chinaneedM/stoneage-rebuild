"""Keep unresolved openings separate from selected receipt controls."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_reply_gaps as gaps
from tools import stoneage_quest_request_reply_sources as src


class ReplyGaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = gaps.report()
        cls.rows = {e["index"]: e for e in cls.report["entries"]}
        cls.samples = list(src.observations())

    def test_all_unresolved_inputs_keep_original_positions_and_evidence(self):
        prior = gaps.outcomes.report(status="opening_only")
        self.assertEqual(self.report["opening_table_sha256"], gaps.outcomes.ROWS_SHA256)
        self.assertEqual(self.report["unresolved_sha256"], prior["sha256"])
        self.assertEqual(self.report["sha256"], gaps.digest(list(self.rows.values())))
        self.assertEqual(list(self.rows), [e["index"] for e in prior["entries"]])
        for e in prior["entries"]:
            published = self.rows[e["index"]]
            self.assertEqual({k: published[k] for k in e}, e)
            self.assertEqual(published["witnesses"], [])
        self.assertEqual(gaps.outcomes.report()["summary"]["returned"], 93)

    def test_compare_every_pair_without_counting_a_position_twice(self):
        summary = self.report["summary"]
        self.assertEqual((summary["inputs"], summary["station_inputs"]), (72, 45))
        self.assertEqual((summary["positions"], summary["comparisons"]), (174, 196))
        self.assertEqual(summary["by_kind"], dict(record=151, matrix=23))
        self.assertEqual(summary["by_category"], dict(ordinary=116, fault=46, drift=10, retry=2))
        self.assertEqual(summary["exact_inputs"], 0)
        self.assertEqual(summary["one_field"], 61)
        self.assertEqual(summary["by_field"], dict(slots=48, end=6, level=5, field17=1, field30=1))
        self.assertEqual(summary["multiple_fields"], [7, 9, 14, 15, 51, 52, 55])
        self.assertEqual(summary["without_reply"], [31, 37, 53, 54])
        for i in range(70, 176, 5):
            a, = self.rows[i]["comparisons"]
            b, = self.rows[i+1]["comparisons"]
            self.assertEqual(a["position"], b["position"])
            self.assertEqual(a["trace"], b["trace"])
            self.assertNotEqual(a["slot_changes"], b["slot_changes"])

    def test_reversals_are_physical_differences_even_if_item_counts_match(self):
        matrix, both = self.rows[65]["comparisons"]
        self.assertEqual(matrix["slot_changes"], [[6, 2508, None]])
        self.assertEqual(both["slot_changes"], [[5, 2507, 2508], [6, 2508, 2507]])
        self.assertEqual(both["differences"]["slots"], gaps.outcomes.report(index=66)["entries"][0]["before"][0])
        moved = [i for i, e in self.rows.items() for c in e["comparisons"] if c["same_items_moved"]]
        self.assertEqual(Counter(moved), {14: 1, 24: 7, 41: 3, 65: 1})
        self.assertEqual(self.rows[24]["comparisons"][0]["slot_changes"], [[6, 2424, 2425], [7, 2425, 2424]])

    def test_different_levels_flags_and_reply_pages(self):
        finish = self.rows[11]["comparisons"][0]
        self.assertEqual((finish["differences"], finish["replies"]), ({"level": 30}, [4, 32, 1]))
        self.assertEqual(self.rows[32]["comparisons"][0]["differences"], {"end": [20, 22]})
        clean, = [c for c in self.rows[41]["comparisons"] if len(c["differences"]) == 1
                  and c["category"] == "ordinary"]
        self.assertEqual((clean["differences"], clean["replies"]), ({"end": [4]}, [4, 32, 32, 1]))
        self.assertEqual(self.rows[58]["comparisons"][0]["differences"], {"field17": 21})
        self.assertEqual(self.rows[59]["comparisons"][0]["replies"], [32, 4, 1])

    def test_field30_expectations_have_no_receipt_blob(self):
        example = self.rows[47]
        self.assertEqual((example["field30"], len(example["comparisons"])), (2, 6))
        self.assertTrue(all("blob" in c and c["differences"]["field30"] != 2 for c in example["comparisons"]))
        extra = example["expectations"]
        self.assertEqual(Counter(c["source"] for c in extra),
                         {src.windows.__name__: 36, src.inputs.__name__: 4, src.ticket.__name__: 1})
        self.assertEqual(sum(c["category"] == "fault" for c in extra), 24)
        for c in extra:
            self.assertNotIn("blob", c)
            self.assertNotEqual(c["differences"]["field30"], 2)
            self.assertEqual(c["kind"], "expectation")
        self.assertEqual(self.report["summary"]["expected_comparisons"], 41)

    def test_same_script_and_header_can_hide_a_different_selection(self):
        summary = self.report["summary"]
        self.assertEqual((summary["other_selections"], summary["other_replies"], summary["other_same_header"]),
                         (49, 44, 19))
        for i, count, header_count in ((31, 2, 2), (37, 3, 1), (53, 24, 8), (54, 20, 8)):
            e = self.rows[i]
            self.assertEqual(e["comparisons"], [])
            others = e["other_selections"]
            self.assertEqual(len(others), count)
            self.assertEqual(sum(c["same_header"] for c in others), header_count)
            for c in others:
                self.assertNotIn([e["ordinal"], e["group"]], c["selections"])
                if i in (53, 54) and c["same_header"]:
                    self.assertEqual(c["selections"][0], [0 if i == 53 else 1, 1])
        self.assertEqual(self.rows[31]["other_selections"][0]["differences"], {"slots": []})

    def test_reselection_and_empty_page_are_distinct(self):
        changed = [(i, c["category"]) for i, e in self.rows.items() for c in e["comparisons"]
                   if c["selection_changed"]]
        self.assertEqual(changed, [(i, "drift") for i in (24, 24, 24, 58, 58, 59, 60)])
        for i in (15, 51):
            notice, = [c for c in self.rows[i]["comparisons"] if c["selections"][-1] is None]
            self.assertEqual(notice["replies"], [4, 1, 1])
            self.assertFalse(notice["selection_changed"])

    def test_filters_are_exact_and_cannot_poison_a_later_lookup(self):
        result = gaps.report(number=28)
        self.assertEqual(result["scope_sha256"], gaps.ROWS_SHA256)
        self.assertEqual(result["sha256"], gaps.digest(result["entries"]))
        self.assertEqual(result["summary"]["inputs"], 45)
        result["entries"][0]["comparisons"].clear()
        self.assertEqual(gaps.report(index=65)["entries"], [self.rows[65]])
        for query in ({"index": 66}, {"index": -1}, {"index": 65.0},
                      {"index": 65, "number": 28}, {"number": False}):
            with self.assertRaises(ValueError):
                gaps.report(**query)

    def test_raw_and_compact_controls_reject_modified_replies(self):
        for module, position in ((src.station.stations, ["observations", "matrix", 0]),
                                 (src.divergent, ["observations", "finish27", 0])):
            sample, = [s for s in self.samples if s[1] is module and s[2] == position]
            for key in ("replies", "selected", "headers"):
                changed = deepcopy(sample[5])
                changed[key].reverse()
                if changed == sample[5]:
                    changed[key][0][1] = True
                with self.assertRaisesRegex(ValueError, "trace differs"):
                    gaps._locate({}, module, position, changed)

    def test_identical_matrix_traces_do_not_identify_their_owners(self):
        matrix = {s[2][2]: s for s in self.samples if s[1] is src.station.stations and s[2][1] == "matrix"}
        positions = {0: 65, 3: 70, 6: 75, 9: 80}
        for i, index in positions.items():
            for j in positions:
                if i != j:
                    changed = list(matrix[i])
                    self.assertEqual(changed[5], matrix[j][5])
                    changed[2] = matrix[j][2]
                    with self.assertRaisesRegex(ValueError, "station owner"):
                        gaps._join([deepcopy(self.rows[index])], [changed])
        for field, value in ((3, [*matrix[0][3][:3], 29, 20]), (4, 0), (6, "insert")):
            changed = list(matrix[0])
            changed[field] = value
            with self.assertRaisesRegex(ValueError, "station owner"):
                gaps._join([deepcopy(self.rows[65])], [changed])

    def test_negative_and_boolean_offsets_never_select_existing_rows(self):
        for index in (-1, False, 0.0):
            with self.assertRaisesRegex(ValueError, "unknown reply position"):
                gaps._locate({}, src.station.stations, ["observations", "matrix", index], {})

    def test_duplicate_positions_and_exact_input_trigger_review(self):
        sample = next(s for s in self.samples if s[2] == ["observations", "finish27", 0])
        with self.assertRaisesRegex(ValueError, "duplicate reply position"):
            gaps._join([deepcopy(self.rows[11])], [sample, sample])
        altered = deepcopy(self.rows[11])
        altered["before"] = sample[3]
        with self.assertRaisesRegex(ValueError, "equal input"):
            gaps._join([altered], [sample])

    def test_physical_slot_comparison_preserves_multiplicity_and_types(self):
        e = dict(before=[[[5, 24], [6, 24], [7, 25]], [1], [], 1, 20], field30=None)
        before = [[[5, 24], [6, 25], [7, 25]], [True], [], True, 20]
        diff = gaps._difference(e, before, 0)
        self.assertFalse(diff["same_items_moved"])
        self.assertEqual(set(diff["differences"]), {"slots", "now", "level", "field30"})
        before[0].append([6, 24])
        with self.assertRaisesRegex(ValueError, "duplicate physical slot"):
            gaps._difference(e, before, 0)

    def test_no_absent_or_interrupted_predecessor_is_used_as_a_return(self):
        with self.assertRaises(ValueError):
            src._prior([{"stop": "return", "post": []}], 0)
        with self.assertRaises(ValueError):
            src._prior([{"stop": "_rand", "post": []}, {}], 1)


class MissingSelections(unittest.TestCase):
    """Cross-check the four absent selections against archived trial boundaries."""

    @classmethod
    def setUpClass(cls):
        from tools import stoneage_quest_request_index as index
        from tools.stoneage_quest_exchange_audit import frozen_catalogue

        cls.rows = {e["index"]: e for e in gaps.report()["entries"] if e["other_selections"]}
        catalogue = frozen_catalogue()
        blocks = {index._key(b): b for b in catalogue["source_event_blocks"]}
        scripts = {s["path"]: s["original_sha256"] for s in catalogue["source_scripts"]}
        details = index._conditions(blocks, scripts)
        cls.sections = {i: [index._section(b, details) for (path, _), b in sorted(blocks.items())
                            if path == e["script"]] for i, e in cls.rows.items()}
        cls.divergent = src.divergent.load_report()["observations"]
        cls.quartet = src.quartet.load_report()["observations"]
        cls.openings = gaps.outcomes.openings.collect()["openings"]

    def missing(self, index, state, ordinal=None):
        # Compare recorded states against the terms of these four scripts only.
        from tools.stoneage_quest_request_condition_coverage import Start, _truth

        if ordinal is None:
            ordinal = self.rows[index]["ordinal"]
        terms, = self.sections[index][ordinal]["conditions"]
        for field, op, _, interval, count in terms:
            self.assertIsNone(interval)
            self.assertIsNone(count)
            self.assertTrue((field == "LV" and op == ">") or
                            (field in ("ITEM", "NOWEV", "ENDEV") and op in ("=", "!=")))
        actor = Start(tuple(item for _, item in state[0]), tuple(state[1]), tuple(state[2]), *state[3:])
        return tuple(j for j, ok in enumerate(_truth(terms, actor, None)) if not ok)

    def test_isolated_checks_include_earlier_sections_and_no_reply(self):
        self.assertEqual(list(self.rows), [31, 37, 53, 54])
        for i, e in self.rows.items():
            ordinal = e["ordinal"]
            self.assertEqual(e["section"], self.sections[i][ordinal]["section_sha256"])
            self.assertEqual(len(self.sections[i]), 5)
            self.assertEqual([s["ordinal"] for s in self.sections[i]], list(range(5)))
            self.assertFalse(self.missing(i, e["before"]))
            self.assertTrue(all(self.missing(i, e["before"], j) for j in range(ordinal)))
            self.assertEqual(self.openings[i], [[ordinal, 1], [0, 12, 235],
                                                list(range(ordinal+1))*2, ([-1]*ordinal+[1])*2])
            self.assertFalse(e["witnesses"])

    def test_each_of_49_starts_misses_a_term_before_any_priority_question(self):
        expected = {31: {(0,): 2}, 37: {(0, 1, 2): 1, (2,): 1, (1, 2): 1},
                    53: {(0,): 12, (0, 1): 11, (1,): 1},
                    54: {(0,): 8, (0, 1, 2): 11, (1, 2): 1}}
        for i, e in self.rows.items():
            missed = Counter()
            for c in e["other_selections"]:
                before = [c["differences"].get(k, v) for k, v in zip(gaps.outcomes.FIELDS[:5], e["before"],
                                                                     strict=True)]
                missed[self.missing(i, before)] += 1
                matched = [j for j in range(5) if not self.missing(i, before, j)]
                self.assertEqual(c["selections"][0], [matched[0], 1] if matched else [-1, -1])
            self.assertEqual(missed, expected[i])

    def test_first_equal_output_was_passed_to_a_different_script(self):
        orders = {k: order for k, _, order, *_ in src.divergent.cases()}
        first, second = self.divergent["initial"][:2]
        a, b = orders["initial"][:2]
        e = self.rows[31]
        self.assertEqual(src.divergent.PATHS[a], e["script"])
        self.assertNotEqual(src.divergent.PATHS[b], e["script"])
        self.assertEqual(first["selected"][0], [2, 1])
        self.assertEqual(first["post"], e["before"])
        self.assertEqual((second["selected"][0], second["cleared"]), ([1, 1], [5]))
        self.assertNotIn(2486, dict(second["post"][0]).values())
        self.assertNotIn("post", self.divergent["initial"][-1])

    def test_later_output_passes_target_terms_but_keeps_an_extra_end_flag(self):
        first, second, third = self.divergent["later"]
        state = first["post"]
        e = self.rows[37]
        self.assertEqual(gaps._difference(e, state, None)["differences"], {"end": [20, 22]})
        self.assertEqual(first["selected"][0], [0, 1])
        self.assertFalse(self.missing(37, state))
        self.assertEqual(second["post"], state)
        order, = [order for k, _, order, *_ in src.divergent.cases() if k == "later"]
        self.assertEqual(order, (6, 1, 2))
        self.assertEqual(src.divergent.PATHS[6], e["script"])
        self.assertTrue(self.missing(37, third["post"]))
        self.assertEqual(self.divergent["without_22"][0]["replies"], [])

    def quartet_states(self):
        for _, group, key, initial, order, _ in src.handoffs._cases():
            before = src._post(initial)
            for site, row in zip(order, self.quartet[group][key], strict=True):
                self.assertEqual(row["stop"], "return")
                yield "route", site, before, row
                before = row["post"]
        for tag, site, state, fault, _ in src.quartet.controls():
            row = self.quartet["controls"][tag]
            yield "fault" if fault else row["stop"], site, src._post(state), row

    def test_no_quartet_contact_combines_all_required_inputs(self):
        kinds, after_53, after_54 = Counter(), Counter(), Counter()
        for kind, _, before, row in self.quartet_states():
            kinds[kind] += 1
            for i in (53, 54):
                self.assertTrue(self.missing(i, before))
            after_53[self.missing(53, row["post"])] += 1
            after_54[self.missing(54, row["post"])] += 1
        self.assertEqual(kinds, {"route": 62, "fault": 10, "return": 5, "_rand": 9})
        self.assertEqual(after_53, {(0, 1): 43, (0,): 23, (1,): 20})
        self.assertEqual(after_54, {(0, 1, 2): 32, (0, 2): 21, (1, 2): 20, (0,): 13})

    def test_completed_flags_distinguish_retained_and_new_values_even_on_failure(self):
        origins = Counter()
        for kind, site, before, row in self.quartet_states():
            after = row["post"]
            for state in (before, after):
                self.assertEqual(10 in state[2], 12 in state[2])
            if 12 not in after[2]:
                continue
            if 12 in before[2]:
                origins["retained"] += 1
                continue
            origins[kind] += 1
            self.assertEqual(site, 10)
            self.assertIn(2419, dict(before[0]).values())
            self.assertNotIn(2419, dict(after[0]).values())
            self.assertNotIn(11, after[1])
            if kind == "fault":
                self.assertFalse(row["inserted"])
        self.assertEqual(origins, {"route": 6, "fault": 2, "retained": 12})


if __name__ == "__main__":
    unittest.main()
