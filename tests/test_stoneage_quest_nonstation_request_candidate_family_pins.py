import unittest

from tools import stoneage_quest_nonstation_request_candidate_family_pins as audit
from tools.stoneage_quest_request_probe import digest


class RequestCandidateFamilyPinsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]

    def test_all_pending_accept_sources_are_pinned_to_existing_family_reports(self):
        self.assertEqual(len(self.rows), 27)
        self.assertEqual(self.doc["summary"]["accept_source_file_pins"], 27)
        self.assertTrue(all(row["accept_source_pinned_in_family_report"] for row in self.rows))

    def test_all_numbered_request_candidates_are_pinned_to_the_same_family_reports(self):
        self.assertEqual(self.doc["summary"]["request_candidate_source_files"], 38)
        self.assertEqual(self.doc["summary"]["request_candidate_source_file_pins"], 38)
        self.assertEqual(self.doc["summary"]["collision_request_candidate_source_files"], 26)
        self.assertEqual(self.doc["summary"]["collision_request_candidate_source_pins"], 26)
        self.assertEqual(self.doc["summary"]["openings_with_all_request_candidates_pinned"], 27)
        self.assertEqual(self.doc["summary"]["openings_with_unpinned_request_candidates"], 0)
        for row in self.rows:
            for candidate in row["request_candidates"]:
                self.assertTrue(candidate["request_source_pinned_in_family_report"])
                self.assertRegex(candidate["request_source_file_sha256"], r"^[0-9a-f]{64}$")
                self.assertRegex(candidate["request_section_sha256"], r"^[0-9a-f]{64}$")
                self.assertRegex(candidate["request_condition_sha256"], r"^[0-9a-f]{64}$")

    def test_family_pins_do_not_promote_pairing_or_execution(self):
        self.assertEqual(self.doc["summary"]["direct_reply_witnesses"], 0)
        self.assertEqual(self.doc["summary"]["service_returns"], 0)
        self.assertEqual(self.doc["summary"]["task_completions"], 0)
        self.assertFalse(self.doc["limits"]["source_file_family_pin_is_section_execution"])
        self.assertFalse(self.doc["limits"]["request_file_family_pin_is_request_accept_pairing"])
        self.assertFalse(self.doc["limits"]["request_accept_pairing_is_reply"])
        self.assertFalse(self.doc["limits"]["reply_is_service_return"])
        self.assertFalse(self.doc["limits"]["service_return_is_task_completion"])

    def test_document_digest(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
