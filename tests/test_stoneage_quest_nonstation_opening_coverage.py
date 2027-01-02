import json
import unittest

# Coverage only: source comparisons never substitute for a direct response.

from tools import stoneage_quest_nonstation_opening_coverage as audit
from tools.stoneage_quest_exchange_audit import frozen_catalogue
from tools.stoneage_quest_request_probe import digest


class NonstationOpeningCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.summary = cls.doc["summary"]
        cls.entries = cls.doc["entries"]
        cls.by_index = {row["index"]: row for row in cls.entries}

    def test_exact_complement_of_the_121_station_openings(self):
        self.assertEqual(len(self.entries), 57)
        self.assertEqual(list(self.by_index), [0, 1, *range(7, 62)])
        self.assertEqual(self.summary["all_openings"], 178)
        self.assertEqual(self.summary["station_openings"], 121)
        self.assertEqual(self.summary["nonstation_openings"], 57)

    def test_status_partition_preserves_returns_stops_and_openings(self):
        self.assertEqual(self.summary["nonstation_status_counts"],
                         {"changed": 3, "inserted": 17, "missing_item": 1,
                          "opening_only": 27, "service_stop": 7, "unchanged": 2})
        self.assertEqual(self.summary["nonstation_opening_only"], 27)
        self.assertEqual(self.summary["nonstation_opening_only_with_reply_gap_review"], 27)
        self.assertEqual(self.summary["nonstation_with_direct_witness"], 30)
        self.assertEqual(self.summary["nonstation_without_direct_witness"], 27)
        self.assertEqual(self.summary["nonstation_service_stops"], 7)
        self.assertEqual(self.summary["nonstation_returned"], 23)
        self.assertEqual(self.summary["nonstation_declined"], 0)

    def test_every_pending_nonstation_input_keeps_its_existing_gap_review(self):
        pending = [row for row in self.entries if row["status"] == "opening_only"]
        self.assertEqual(len(pending), 27)
        self.assertTrue(all(row["reply_gap_review"] is not None for row in pending))
        self.assertTrue(all(row["reply_gap_review"]["comparisons"] >= 0 for row in pending))
        self.assertTrue(all(row["reply_gap_review"]["expectations"] >= 0 for row in pending))
        self.assertTrue(all(row["reply_gap_review"]["other_selections"] >= 0 for row in pending))

    def test_emit_independent_accept_target_prefix_for_ordinal_crosscheck(self):
        from tools import stoneage_quest_request_accept_openings as openings
        _, table = openings.index.collect()
        targets = openings._targets(table)
        prefix = list(openings._ordinary(targets))
        catalogue = frozen_catalogue()
        blocks = {(row["script_path"], row["script_block_ordinal"]): row
                  for row in catalogue["source_event_blocks"]}
        pending = [row for row in self.entries if row["status"] == "opening_only"]
        self.assertEqual(len(prefix), 62)
        for row in pending:
            index = row["index"]
            self.assertGreaterEqual(index, 7)
            self.assertLess(index, len(prefix))
            self.assertEqual(prefix[index],
                             (row["script"], row["ordinal"], row["group"]))
            block = blocks[row["script"], row["ordinal"]]
            self.assertEqual(block["raw_type"], "ACCEPT")
            self.assertEqual(block["event_number"], row["number"])
            self.assertEqual(
                block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                row["section"])
        print("QUEST_NONSTATION_ACCEPT_SOURCE_BINDINGS " + json.dumps({
            "pending_openings": len(pending),
            "exact_accept_source_bindings": len(pending),
            "source_section_hashes": len({row["section"] for row in pending}),
        }, sort_keys=True, separators=(",", ":")))

    def test_emit_compact_pending_source_targets_for_next_branch_audit(self):
        pending = [row for row in self.entries if row["status"] == "opening_only"]
        self.assertEqual(len(pending), 27)
        targets = [{
            "index": row["index"],
            "number": row["number"],
            "script": row["script"],
            "ordinal": row["ordinal"],
            "group": row["group"],
            "section_sha256": row["section"],
            "header": row["header"],
            "field30": row["field30"],
            "comparisons": row["reply_gap_review"]["comparisons"],
            "expectations": row["reply_gap_review"]["expectations"],
            "other_selections": row["reply_gap_review"]["other_selections"],
        } for row in pending]
        self.assertTrue(all(row["witness_count"] == 0 for row in pending))
        print("QUEST_NONSTATION_PENDING_BRANCH_TARGETS " +
              json.dumps(targets, sort_keys=True, separators=(",", ":")))

    def test_four_terminal_inputs_remain_opening_only_and_unresolved(self):
        for index in (11, 32, 53, 54):
            self.assertEqual(self.by_index[index]["status"], "opening_only")
            self.assertIsNotNone(self.by_index[index]["reply_gap_review"])
        self.assertEqual(self.summary["terminal_inputs_still_opening_only"], [11, 32, 53, 54])

    def test_source_positions_are_deduplicated_without_merging_trial_results(self):
        self.assertGreater(self.summary["source_reference_occurrences"], 0)
        self.assertGreater(self.summary["unique_source_positions"], 0)
        self.assertLessEqual(self.summary["unique_source_positions"],
                             self.summary["source_reference_occurrences"])
        self.assertEqual(
            self.summary["repeated_source_position_occurrences"],
            self.summary["source_reference_occurrences"] - self.summary["unique_source_positions"],
        )

    def test_comparisons_and_expectations_are_not_promoted_to_witnesses(self):
        self.assertFalse(self.doc["limits"]["comparison_is_direct_witness"])
        self.assertFalse(self.doc["limits"]["expectation_is_observation"])
        self.assertFalse(self.doc["limits"]["cross_trial_state_match_is_continuous_session"])
        self.assertFalse(self.doc["limits"]["native_runtime_execution_proven"])
        self.assertFalse(self.doc["limits"]["player_save_read_or_write"])
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])
        for row in self.entries:
            if row["status"] == "opening_only":
                self.assertEqual(row["witness_count"], 0)
            else:
                self.assertGreater(row["witness_count"], 0)

    def test_report_digest_is_stable(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
