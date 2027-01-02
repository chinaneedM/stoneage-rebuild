import unittest

from tools import stoneage_quest_nonstation_quest22_source_branch_join as audit


class Quest22SourceBranchJoin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {row["opening_index"]: row for row in cls.doc["rows"]}

    def test_three_openings_bind_exact_accept_sections_and_groups(self):
        self.assertEqual(self.doc["openings"], 3)
        expected = {
            38: ("jaruga/event/hekisei01", 0, 1, 46),
            39: ("jaruga/event/hekisei03", 1, 1, 46),
            40: ("jaruga/event/hekisei03", 1, 2, 46),
        }
        self.assertEqual(set(self.rows), set(expected))
        for index, (path, ordinal, group, number) in expected.items():
            row = self.rows[index]
            self.assertEqual((row["script"], row["ordinal"], row["group"], row["event_number"]),
                             (path, ordinal, group, number))
            self.assertEqual(row["event_type"], "ACCEPT")
            self.assertEqual(len(row["source_file_sha256"]), 64)
            self.assertEqual(len(row["condition_sha256"]), 64)
            self.assertEqual(len(row["section_sha256"]), 64)
            self.assertTrue(row["create_owners"])
            self.assertTrue(all(owner["origin_class"] == "UNRESOLVED"
                                for owner in row["create_owners"]))

    def test_same_source_section_can_own_distinct_condition_groups(self):
        a, b = self.rows[39], self.rows[40]
        self.assertEqual((a["script"], a["ordinal"], a["section_sha256"]),
                         (b["script"], b["ordinal"], b["section_sha256"]))
        self.assertNotEqual(a["group"], b["group"])

    def test_source_audit_does_not_close_reply_gap_or_task(self):
        self.assertEqual(self.doc["direct_reply_witnesses"], 0)
        self.assertFalse(self.doc["task_completion_proven"])
        for row in self.rows.values():
            self.assertEqual(row["status"], "source_branch_audited_reply_still_open")
            self.assertEqual(row["direct_reply_witnesses"], 0)


if __name__ == "__main__":
    unittest.main()
