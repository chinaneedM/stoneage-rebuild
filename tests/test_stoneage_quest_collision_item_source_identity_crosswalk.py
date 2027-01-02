import unittest

from tools import stoneage_quest_collision_item_source_identity_crosswalk as audit
from tools.stoneage_quest_request_probe import digest


class CollisionItemSourceIdentityCrosswalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()

    def test_quest13_and_quest26_item_2414_share_exact_original_itemset_row(self):
        row = self.doc["exact_cross_report_identity"]
        self.assertTrue(row["exact_original_itemset_row_identity"])
        self.assertTrue(row["exact_image_alias_identity"])
        self.assertTrue(row["exact_preview_png_identity"])
        self.assertEqual(row["q26_item"]["source_row_sha256"],
                         row["q13_item"]["source_row_sha256"])

    def test_same_image_alias_and_png_do_not_merge_distinct_itemset_rows(self):
        pairs = self.doc["shared_image_alias_nonidentity_pairs"]
        self.assertEqual(len(pairs), 2)
        for pair in pairs:
            self.assertTrue(pair["same_image_alias"])
            self.assertTrue(pair["same_preview_png"])
            self.assertFalse(pair["same_original_itemset_row"])
        self.assertEqual(pairs[0]["left"]["item_id"], 2415)
        self.assertEqual(pairs[0]["right"]["item_id"], 2424)
        self.assertEqual(pairs[1]["left"]["item_id"], 2425)
        self.assertEqual(pairs[1]["right"]["item_id"], 2426)

    def test_item_identity_does_not_promote_execution_or_official_deployment(self):
        self.assertFalse(self.doc["limits"]["image_alias_is_item_identity"])
        self.assertFalse(self.doc["limits"]["preview_png_is_item_identity"])
        self.assertFalse(self.doc["limits"]["shared_source_row_is_official_deployment_identity"])
        self.assertFalse(self.doc["limits"]["item_metadata_proves_request_accept_pairing"])
        self.assertFalse(self.doc["limits"]["item_metadata_proves_transfer"])

    def test_document_digest(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
