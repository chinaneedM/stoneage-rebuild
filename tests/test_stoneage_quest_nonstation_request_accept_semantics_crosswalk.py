import unittest

from tools import stoneage_quest_nonstation_request_accept_semantics_crosswalk as audit
from tools.stoneage_quest_request_probe import digest


class NonstationRequestAcceptSemanticsCrosswalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {row["opening_index"]: row for row in cls.doc["entries"]}

    def test_all_27_pending_openings_bind_to_exact_accept_index_rows(self):
        self.assertEqual(len(self.rows), 27)
        self.assertEqual(list(self.rows), [
            7, 8, 9, 10, 11, 12, 14, 15, 24, 31, 32, 36, 37, 38,
            39, 40, 41, 47, 51, 52, 53, 54, 55, 57, 58, 59, 60,
        ])
        for row in self.rows.values():
            request = row["request_pair"]["request"]
            if request is not None:
                self.assertEqual(row["number"], request["event_number"])
            self.assertEqual(len(row["source_file_sha256"]), 64)
            self.assertEqual(len(row["section_sha256"]), 64)
            self.assertEqual(len(row["condition_sha256"]), 64)
            self.assertTrue(row["npc_create_owners"])
            self.assertEqual(row["direct_reply_witnesses"], 0)

    def test_condition_groups_and_request_pairing_remain_explicit(self):
        for row in self.rows.values():
            group_sizes = row["group_sizes"]
            if group_sizes:
                self.assertGreaterEqual(row["group"], 1)
                self.assertLessEqual(row["group"], len(group_sizes))
            pair = row["request_pair"]
            if pair["status"] == "one_each":
                self.assertIsNotNone(pair["request"])
                if pair["selected_accept_condition"] is not None:
                    self.assertIsInstance(pair["selected_accept_condition"], list)
            else:
                self.assertIsNone(pair["request"])

    def test_source_semantics_are_not_promoted_to_execution(self):
        self.assertEqual(self.doc["summary"]["pending_openings"], 27)
        self.assertEqual(self.doc["summary"]["direct_reply_witnesses"], 0)
        self.assertFalse(self.doc["limits"]["source_metadata_is_runtime_execution"])
        self.assertFalse(self.doc["limits"]["request_accept_number_match_is_completion"])
        self.assertFalse(self.doc["limits"]["item_reference_is_item_transfer"])
        self.assertFalse(self.doc["limits"]["native_runtime_execution_proven"])
        self.assertFalse(self.doc["limits"]["player_save_read_or_write"])
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
