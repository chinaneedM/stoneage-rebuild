import unittest

from tools import stoneage_quest_reciprocal_request_accept_source_structure as audit
from tools.stoneage_quest_request_probe import digest

class ReciprocalRequestAcceptSourceStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()

    def test_quest26_has_two_opposite_item_reference_directions(self):
        row = self.doc["quest26_structure"]
        self.assertEqual(row["a_request_to_b_accept_item"], 2414)
        self.assertTrue(row["b_accept_deletes_same_item"])
        self.assertEqual(row["b_request_to_a_accept_item"], 2415)
        self.assertTrue(row["a_accept_deletes_same_item"])
        self.assertEqual(row["a_accept_getitem"], ["2414"])
        self.assertEqual(row["b_accept_getitem"], ["2415"])
        self.assertEqual(row["a_request_sp"], "LV>0&SP=1,LV>0&SP=2")
        self.assertEqual(row["b_request_sp"], "LV>0&SP=0,LV>0&SP=3")
        self.assertEqual(
            self.doc["quest26"]["side_a_clean"]["condition"],
            "ENDEV=2&ITEM!=2414&SP=0,ENDEV=2&ITEM!=2414&SP=3",
        )
        self.assertEqual(
            self.doc["quest26"]["side_b_clean"]["condition"],
            "ENDEV=2&ITEM!=2415&SP=1,ENDEV=2&ITEM!=2415&SP=2",
        )
        self.assertEqual(
            self.doc["quest26"]["side_a_accept"]["condition"], "NOWEV=2&ITEM=2415"
        )
        self.assertEqual(
            self.doc["quest26"]["side_b_accept"]["condition"], "NOWEV=2&ITEM=2414"
        )
        self.assertEqual(row["a_accept_endsetflg"], ["2"])
        self.assertEqual(row["b_accept_endsetflg"], ["2"])
        self.assertFalse(row["runtime_exchange_observed"])

    def test_quest13_has_two_item_matched_request_accept_stages(self):
        row = self.doc["quest13_structure"]
        self.assertEqual((row["event7_request_grant"], row["event7_accept_debit"]), (2425, 2425))
        self.assertEqual(row["event7_accept_additional_debit"], 2424)
        self.assertEqual((row["event8_request_grant"], row["event8_accept_debit"]), (2426, 2426))
        self.assertEqual(row["event8_accept_grant"], [{"item_id": 1206, "explicit_quantity": None}])
        self.assertIn("ENDEV=7", row["event8_request_condition"])
        self.assertEqual(row["event7_accept_endsetflg"], [7])
        self.assertEqual(row["event8_request_endev_read"], "ENDEV=7")
        self.assertEqual(row["event8_accept_endsetflg"], [8])
        self.assertTrue(row["same_numeric_event7_write_event8_read"])
        self.assertFalse(row["endsetflg_endev_runtime_semantic_equivalence_verified"])
        self.assertFalse(row["runtime_sequence_observed"])

    def test_all_events_retain_exact_file_and_section_sha(self):
        for family in ("quest13", "quest26"):
            for row in self.doc[family].values():
                self.assertRegex(row["file_sha256"], r"^[0-9a-f]{64}$")
                self.assertRegex(row["section_sha256"], r"^[0-9a-f]{64}$")
                self.assertIsInstance(row["condition"], str)

    def test_static_structure_does_not_promote_execution_or_completion(self):
        for key, value in self.doc["limits"].items():
            if key != "official_deployment_authenticated":
                self.assertFalse(value)
        self.assertFalse(self.doc["limits"]["official_deployment_authenticated"])

    def test_document_digest(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))

if __name__ == "__main__":
    unittest.main()