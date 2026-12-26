import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_ticket_references as refs


class TicketReferenceTests(unittest.TestCase):
    def test_item_code_is_not_part_of_a_longer_number(self):
        lines = b"12422|24220|002422|2422\n\n2422,2422\n"
        self.assertEqual([(n, i) for n, _, i in refs._hits(lines)], [(1, 12), (1, 19), (3, 0), (3, 5)])

    def test_only_the_two_stores_and_gate_conditions(self):
        doc = refs.report()
        self.assertEqual((doc["npc_files"], len(doc["table_files"]), doc["numeric_task_grants"]), (2205, 11, 0))
        self.assertEqual([site for site, _, k in doc["npc"] if k == "stock"], [1100, 4000])
        self.assertEqual([site for site, _, k in doc["npc"] if k == "condition"], [28, 32])
        self.assertEqual(len(doc["npc"]), 6)
        self.assertFalse(any(doc["limits"].values()))

    def test_enemy_column_is_separate_from_item_definitions(self):
        doc = refs.report()
        self.assertEqual([v[2:] for v in doc["tables"]],
                         [[4, "distinct_numeric_column"], [17, "definition"], [17, "definition"]])
        changed = refs._expected()
        changed["tables"][0][-1] = "drop"
        with patch.object(refs, "_measure", return_value=changed), self.assertRaises(ValueError):
            refs.report("unused")

    def test_missing_bound_file_rejected(self):
        with patch.object(refs, "read", return_value={"source_files": []}), self.assertRaises(ValueError):
            refs.report()


if __name__ == "__main__":
    unittest.main()
