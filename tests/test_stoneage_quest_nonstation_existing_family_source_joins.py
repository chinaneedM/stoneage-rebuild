import unittest

from tools import stoneage_quest_nonstation_existing_family_source_joins as audit


class ExistingFamilySourceJoins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {row["opening_index"]: row for row in cls.doc["rows"]}

    def test_six_pending_openings_bind_expected_closed_accept_sections(self):
        self.assertEqual(self.doc["openings"], 8)
        expected = {
            0: ("extra/event/hougyoku", 0, 45, "hougyoku"),
            1: ("extra/event/marju", 1, 38, "marju"),
            13: ("giiru/event/sink/sink02", 0, 40, "sink"),
            16: ("jaruga/event/event01_1", 0, 1, "herb"),
            59: ("seimu/event/event01_2", 1, 34, "dream"),
            60: ("seimu/event/event01_2", 2, 33, "dream"),
            57: ("sainasu/event/event13_1", 0, 13, "event13"),
            58: ("sainasu/event/genou_1", 0, 42, "genou"),
        }
        self.assertEqual(set(self.rows), set(expected))
        for index, (path, ordinal, number, family) in expected.items():
            row = self.rows[index]
            self.assertEqual((row["script"], row["ordinal"], row["event_number"], row["family"]),
                             (path, ordinal, number, family))
            self.assertEqual(row["event_type"], "ACCEPT")
            self.assertEqual(len(row["source_file_sha256"]), 64)
            self.assertEqual(len(row["condition_sha256"]), 64)
            self.assertEqual(len(row["section_sha256"]), 64)
            self.assertTrue(row["create_owners"])

    def test_source_joins_do_not_create_reply_witness_or_task_completion(self):
        self.assertEqual(self.doc["direct_reply_witnesses"], 0)
        self.assertFalse(self.doc["task_completion_proven"])
        for row in self.rows.values():
            self.assertEqual(row["status"], "source_branch_audited_reply_still_open")
            self.assertEqual(row["direct_reply_witnesses"], 0)
            self.assertTrue(all(owner["origin_class"] == "UNRESOLVED"
                                for owner in row["create_owners"]))


if __name__ == "__main__":
    unittest.main()
