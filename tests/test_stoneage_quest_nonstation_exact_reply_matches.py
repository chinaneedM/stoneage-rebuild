import unittest

from tools import stoneage_quest_nonstation_exact_reply_matches as audit
from tools.stoneage_quest_request_probe import digest


class NonstationExactReplyIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.summary = cls.doc["summary"]
        cls.targets = cls.doc["targets"]

    def test_all_23_targets_remain_opening_only_without_exact_identity(self):
        self.assertEqual(len(self.targets), 23)
        self.assertEqual(self.summary["target_count"], 23)
        self.assertEqual(self.summary["opening_only_count"], 23)
        self.assertEqual(self.summary["exact_input_identity_match_count"], 0)
        self.assertEqual(self.summary["direct_witness_count"], 0)
        self.assertTrue(all(row["exact_input_identity_match_count"] == 0 for row in self.targets))
        self.assertTrue(all(row["direct_witness_count"] == 0 for row in self.targets))

    def test_candidate_classes_remain_separate(self):
        self.assertEqual(self.summary["comparison_count"], 147)
        self.assertEqual(self.summary["expectation_count"], 41)
        self.assertEqual(self.summary["other_selection_count"], 5)
        self.assertEqual(
            self.summary["source_reference_occurrences"],
            self.summary["unique_source_positions"] + self.summary["repeated_source_position_occurrences"],
        )
        self.assertFalse(self.doc["limits"]["comparison_is_direct_witness"])
        self.assertFalse(self.doc["limits"]["expectation_is_observation"])
        self.assertFalse(self.doc["limits"]["other_selection_is_target_reply"])

    def test_exact_identity_uses_all_required_input_dimensions(self):
        self.assertTrue(self.doc["limits"]["exact_identity_requires_script_block_group_header_and_all_six_state_fields"])
        for row in self.targets:
            self.assertGreaterEqual(row["comparison_count"], 0)
            self.assertGreaterEqual(row["expectation_count"], 0)
            self.assertGreaterEqual(row["other_selection_count"], 0)
            for ref in row["source_references"]:
                self.assertIsInstance(ref["source"], str)
                self.assertIsInstance(ref["position"], list)

    def test_no_runtime_or_player_completion_claims(self):
        for key in (
            "service_stop_is_success",
            "cross_trial_state_is_continuous_session",
            "native_dispatch_or_service_return_proven",
            "player_save_read_or_write",
            "gameplay_enabled",
        ):
            self.assertFalse(self.doc["limits"][key])

    def test_report_digest_is_stable(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


    def test_observations_and_comparisons_are_distinct(self):
        self.assertEqual(self.summary["curated_reply_source_positions"], 425)
        self.assertEqual(self.summary["unique_reply_source_positions"], 425)
        self.assertEqual(self.summary["direct_input_responses"], 0)
        self.assertEqual(self.doc["sources"]["reply_source_manifest_sha256"],
                         digest(self.doc["sources"]["reply_source_manifest"]))
        self.assertEqual([t["index"] for t in self.targets], list(audit.inventory.EXPECTED_INDICES))
        self.assertFalse({11, 32, 53, 54} & {t["index"] for t in self.targets})
        states = {t["index"]: digest(t["before"]) for t in self.targets}
        for row in self.doc["matches"]:
            self.assertEqual(row["source_state_sha256"], states[row["target_index"]])
            self.assertIn(row["source_kind"], ("record", "matrix"))
            self.assertFalse(row["direct_input_response"])


class ReplyClassificationTests(unittest.TestCase):
    def classify(self, *, path="sample", field=2, section="a"*64, label="", before=None, **changes):
        state = [[[5, 3]], [4], [], 1, 20]
        target = dict(script="sample", ordinal=0, group=1, header=[0, 12, 235],
                      before=state, field30=2, section="a"*64)
        row = dict(headers=[[12, 235], [1, 430]], selected=[[0, 1]]*3, replies=[4, 1],
                   stop="return", post=state)
        row.update(changes)
        return audit._classify(target, path, state if before is None else before, field, row, section, label)

    def test_complete_return_and_decline_are_distinct(self):
        self.assertTrue(self.classify()["direct_accept_response"])
        refusal = self.classify(headers=[[12, 235]], selected=[[0, 1], None], replies=[8])
        self.assertTrue(refusal["direct_decline_response"])
        self.assertFalse(refusal["direct_accept_response"])

    def test_state_and_typed_identity_checks(self):
        for delta in (dict(path="other"), dict(section=None), dict(section="b"*64), dict(field=None),
                      dict(selected=[[False, 1]]*3), dict(selected=[[0, True]]*3),
                      dict(headers=[[32, 235], [1, 430]]), dict(before=[[[6, 3]], [4], [], 1, 20])):
            with self.subTest(delta=delta):
                result = self.classify(**delta)
                self.assertFalse(result["exact_target_input_identity"])
                self.assertFalse(result["direct_input_response"])

    def test_no_promotion_for_incomplete_or_control_observations(self):
        for delta in (dict(stop="_rand"), dict(post=None), dict(post=[]), dict(selected=[[0, 1]]),
                      dict(replies=[]), dict(label="drift"), dict(label="factory")):
            with self.subTest(delta=delta):
                result = self.classify(**delta)
                self.assertTrue(result["exact_target_input_identity"])
                self.assertFalse(result["direct_input_response"])


if __name__ == "__main__":
    unittest.main()
