import unittest

from tools import stoneage_quest_nonstation_private_archive_source_recheck as audit
from tools.stoneage_quest_request_probe import digest


class PrivateArchiveSourceRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()

    def test_private_archive_and_exact_source_scope(self):
        self.assertEqual(self.doc["private_source"]["sha256"],
                         "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f")
        self.assertEqual(self.doc["summary"]["target_count"], 23)
        self.assertEqual(self.doc["summary"]["unique_original_script_files"], 20)
        self.assertEqual(self.doc["summary"]["exact_source_file_sha_matches"], 23)
        self.assertEqual(self.doc["summary"]["exact_accept_section_sha_matches"], 23)

    def test_same_script_requests_are_inventory_not_dispatch(self):
        self.assertEqual(self.doc["summary"]["same_script_request_sections"], 24)
        self.assertEqual(self.doc["summary"]["scripts_with_same_script_request"], 16)
        self.assertTrue(self.doc["limits"]["same_script_request_is_not_proof_of_accept_dispatch"])
        self.assertTrue(self.doc["limits"]["same_script_item_reference_is_not_item_transfer"])

    def test_malformed_eventno_section_is_preserved_in_ordinal_census(self):
        self.assertEqual(self.doc["summary"]["malformed_or_missing_eventno_sections"], 1)
        anomaly, = self.doc["source_format_anomalies"]
        self.assertEqual(anomaly["script"], "giiru/event/garunaev6")
        self.assertEqual(anomaly["ordinal"], 3)
        self.assertIsNone(anomaly["source_eventno_line"])
        target = next(row for row in self.doc["entries"] if row["index"] == 10)
        self.assertEqual(target["ordinal"], 6)
        self.assertEqual(target["source_type_line"], 62)
        self.assertNotEqual(target["ordinal"], 5)

    def test_no_runtime_or_completion_promotion(self):
        self.assertEqual(self.doc["summary"]["direct_reply_witnesses"], 0)
        self.assertEqual(self.doc["summary"]["service_returns"], 0)
        self.assertEqual(self.doc["summary"]["task_completions"], 0)
        self.assertFalse(self.doc["limits"]["service_return_proven"])
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])

    def test_digest_projection_is_stable(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(digest(body), self.doc.get("sha256", digest(body)))


if __name__ == "__main__":
    unittest.main()
