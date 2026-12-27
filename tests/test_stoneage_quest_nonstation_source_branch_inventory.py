import unittest

from tools import stoneage_quest_nonstation_source_branch_inventory as audit
from tools.stoneage_quest_request_probe import digest


class NonstationSourceBranchInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.summary = cls.doc["summary"]
        cls.targets = cls.doc["targets"]

    def test_exact_23_pending_target_scope_and_source_hashes(self):
        self.assertEqual(len(self.targets), 23)
        self.assertEqual(len({row["script"] for row in self.targets}), self.summary["unique_scripts"])
        self.assertEqual(self.summary["source_block_status_counts"], {"SOURCE_BLOCK_AND_SECTION_MATCH": 23})
        self.assertEqual(self.doc["sources"]["pending_targets_blob"], audit.TARGETS_BLOB)
        self.assertEqual(len(self.doc["sources"]["quest_catalogue_blob"]), 40)
        self.assertEqual(len(self.doc["sources"]["npc_index_blob"]), 40)

    def test_source_block_statuses_preserve_exact_section_identity(self):
        allowed = {
            "SOURCE_BLOCK_AND_SECTION_MATCH",
            "SOURCE_BLOCK_MISSING",
            "SOURCE_SCRIPT_MISSING",
            "SOURCE_BLOCK_NOT_ACCEPT",
            "SECTION_HASH_MISMATCH",
            "SCRIPT_SHA_MISMATCH",
        }
        for row in self.targets:
            self.assertIn(row["source_status"], allowed)
            block = row["source_block"]
            if row["source_status"] == "SOURCE_BLOCK_AND_SECTION_MATCH":
                self.assertEqual(block["raw_type"], "ACCEPT")
                self.assertEqual(block["section_sha256"], row["section_expected"])
                self.assertEqual(row["source_script"]["sha256"], block["source_file_sha256"])

    def test_npc_bindings_are_source_references_not_character_authentication(self):
        for row in self.targets:
            for binding in row["npc_bindings"]:
                self.assertIn(binding["status"], ("BOUND", "PARTIAL_BINDING", "CREATE_ROW_MISSING"))
                if binding["status"] != "CREATE_ROW_MISSING":
                    self.assertIsInstance(binding["floor_id"], int)
                    self.assertEqual(len(binding["spawn_coordinate"]), 2)
                    self.assertIn(binding["dat"]["status"], ("CRC_READ_ERROR", "DECODED_ROW", "NO_ROW"))
        self.assertFalse(self.doc["limits"]["npc_creation_reference_proves_historical_character_authentication"])

    def test_item_crosswalk_is_explicit_and_does_not_claim_acquisition(self):
        self.assertEqual(self.summary["target_item_id_count"], len(self.summary["target_item_ids"]))
        for row in self.targets:
            for item in row["item_crosswalk"]:
                self.assertIsInstance(item["item_id"], int)
                if item["found_in_two_itemset_indexes"]:
                    self.assertIsNotNone(item["itemset_row_sha256"])
                    self.assertIsNotNone(item["itemset0710_row_sha256"])
        self.assertFalse(self.doc["limits"]["itemset_presence_proves_item_acquisition"])

    def test_map_grid_and_dat_status_are_separate(self):
        for row in self.targets:
            for binding in row["npc_bindings"]:
                grid = binding["map_grid"]
                if grid["map_file"] is not None:
                    self.assertGreater(grid["width"], 0)
                    self.assertGreater(grid["height"], 0)
                    self.assertIsInstance(grid["coordinate_in_grid"], bool)
                self.assertIn(binding["dat"]["status"], ("CRC_READ_ERROR", "DECODED_ROW", "NO_ROW"))
        self.assertFalse(self.doc["limits"]["map_grid_proves_terrain_or_collision"])

    def test_no_runtime_or_player_completion_claims(self):
        for key in (
            "condition_hash_and_keyword_inventory_is_not_full_predicate_evaluation",
            "source_block_metadata_is_not_native_dispatch",
            "direct_reply_or_continuous_session_inferred",
        ):
            self.assertTrue(self.doc["limits"][key])
        for key in (
            "player_save_read_or_write",
            "gameplay_enabled",
            "original_retail_or_live_server_authenticated",
        ):
            self.assertFalse(self.doc["limits"][key])

    def test_report_digest_is_stable(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
