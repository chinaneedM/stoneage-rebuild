import unittest

from tools import stoneage_quest_nonstation_quest12_source_branch_join as audit


class Quest12SourceBranchJoin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.row, = cls.doc["rows"]

    def test_opening_binds_exact_accept_section_and_create(self):
        row = self.row
        self.assertEqual(self.doc["openings"], 1)
        self.assertEqual((row["opening_index"], row["script"], row["ordinal"],
                          row["request_number"], row["event_number"]),
                         (12, "giiru/event/giruev2_2", 3, 27, 27))
        self.assertEqual(row["event_type"], "ACCEPT")
        self.assertEqual(len(row["source_file_sha256"]), 64)
        self.assertEqual(len(row["condition_sha256"]), 64)
        self.assertEqual(len(row["section_sha256"]), 64)
        self.assertTrue(row["create_owners"])
        self.assertTrue(all(owner["origin_class"] == "UNRESOLVED"
                            for owner in row["create_owners"]))

    def test_source_audit_does_not_close_reply_gap_or_task(self):
        self.assertEqual(self.doc["direct_reply_witnesses"], 0)
        self.assertFalse(self.doc["task_completion_proven"])
        self.assertEqual(self.row["status"], "source_branch_audited_reply_still_open")


if __name__ == "__main__":
    unittest.main()
