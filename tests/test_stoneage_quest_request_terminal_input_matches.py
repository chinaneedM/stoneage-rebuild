import json
import unittest

from tools import stoneage_quest_request_terminal_input_matches as audit
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_exchange_audit import ROOT, REC


class TerminalInputReplyMatchesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.summary = cls.doc["summary"]

    def test_only_the_four_unresolved_terminal_openings_are_in_scope(self):
        self.assertEqual([row["index"] for row in self.doc["targets"]], [11, 32, 53, 54])
        self.assertEqual(self.summary["unresolved_terminal_inputs"], 4)
        self.assertTrue(all(row["status"] == "opening_only" for row in self.doc["targets"]))

    def test_curated_reply_source_positions_are_unique_and_pinned(self):
        self.assertGreater(self.summary["curated_reply_source_positions"], 0)
        self.assertEqual(
            self.summary["curated_reply_source_positions"],
            self.summary["unique_reply_source_positions"],
        )
        self.assertGreater(self.summary["source_files"], 0)
        self.assertEqual(
            self.doc["sources"]["reply_source_manifest_sha256"],
            digest(self.doc["sources"]["reply_source_manifest"]),
        )

    def test_every_match_is_an_exact_five_field_state_match(self):
        for row in self.doc["matches"]:
            self.assertTrue(row["same_five_fields"])
            self.assertEqual(row["source_state_sha256"],
                             next(t["state_sha256"] for t in self.doc["targets"]
                                  if t["index"] == row["target_index"]))
            self.assertEqual(len(row["source_trace_sha256"]), 64)

    def test_no_exact_target_acceptance_is_created_or_inferred(self):
        self.assertEqual(self.summary["direct_accept_responses"], 0)
        self.assertFalse(self.doc["limits"]["cross_script_state_match_is_direct_reply"])
        self.assertFalse(self.doc["limits"]["direct_accept_response_created"])
        self.assertFalse(self.doc["limits"]["continuous_player_session_proven"])
        self.assertFalse(self.doc["limits"]["service_return_inferred"])
        self.assertFalse(self.doc["limits"]["player_write"])
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])

    def test_direct_identity_requires_every_source_dimension(self):
        for row in self.doc["matches"]:
            if row["exact_target_input_identity"]:
                self.assertTrue(row["same_script"])
                self.assertTrue(row["same_ordinal"])
                self.assertTrue(row["same_group"])
                self.assertTrue(row["same_header"])
                self.assertTrue(row["same_section"])
                self.assertTrue(row["same_field30"])
            if row["direct_accept_response"]:
                self.assertTrue(row["exact_target_input_identity"])
                self.assertEqual(row["reply_class"], "accepted_sequence")

    def test_archived_input_match_report_matches_the_pinned_generator(self):
        path = ROOT / REC / "STONEAGE-QUEST-TERMINAL-INPUT-MATCHES-20261227.json"
        archived = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(archived, self.doc)
        self.assertEqual(
            archived["sha256"],
            "bd38f2d59193dbb8eefecd8d44daa87f4077bc62685414e07cce3bcbe16358b4",
        )

    def test_bounded_curated_scope_has_no_exact_terminal_input_match(self):
        self.assertEqual(self.summary["curated_reply_source_positions"], 425)
        self.assertEqual(self.summary["unique_reply_source_positions"], 425)
        self.assertEqual(self.summary["source_files"], 12)
        self.assertEqual(self.summary["five_field_match_links"], 0)
        self.assertEqual(self.summary["targets_with_five_field_matches"], 0)
        self.assertEqual(self.summary["exact_target_input_identities"], 0)
        self.assertEqual(self.summary["direct_input_responses"], 0)
        self.assertEqual(self.summary["direct_accept_responses"], 0)
        self.assertEqual(self.summary["direct_decline_responses"], 0)

    def test_report_digest_is_stable(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
