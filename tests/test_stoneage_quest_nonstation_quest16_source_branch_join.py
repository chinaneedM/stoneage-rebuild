import unittest

from tools import stoneage_quest_nonstation_quest16_source_branch_join as audit


class Quest16SourceBranchJoin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {row["opening_index"]: row for row in cls.doc["rows"]}

    def test_two_openings_bind_exact_accept_sections(self):
        self.assertEqual(self.doc["openings"], 2)
        self.assertEqual(set(self.rows), {14, 15})
        expected = {
            14: ("jaruga/event/20501ev1", 1, 19),
            15: ("jaruga/event/20501ev3", 2, 18),
        }
        for index, (path, ordinal, number) in expected.items():
            row = self.rows[index]
            self.assertEqual((row["script"], row["ordinal"], row["event_number"]),
                             (path, ordinal, number))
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
        for row in self.rows.values():
            self.assertEqual(row["status"], "source_branch_audited_reply_still_open")
            self.assertEqual(row["direct_reply_witnesses"], 0)


if __name__ == "__main__":
    unittest.main()
