import unittest

from tools import stoneage_quest_nonstation_priority_request_accept_raw_conditions as audit


class PriorityRequestAcceptRawConditionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.rows = cls.doc["entries"]

    def test_ten_priority_edges_and_raw_condition_hashes(self):
        self.assertEqual(self.doc["summary"]["priority_edges"], 10)
        self.assertEqual(self.doc["summary"]["unique_target_indices"], 9)
        self.assertEqual(self.doc["summary"]["same_event_number_edges"], 10)
        self.assertTrue(self.doc["summary"]["all_request_accept_section_hashes_bound"])
        for row in self.rows:
            self.assertTrue(row["same_event_number"])
            self.assertEqual(row["request"]["condition_sha256"],
                             __import__("hashlib").sha256(row["request"]["condition"].encode()).hexdigest())
            self.assertEqual(row["accept"]["condition_sha256"],
                             __import__("hashlib").sha256(row["accept"]["condition"].encode()).hexdigest())

    def test_required_item_grants_extra_debits_and_reward_are_separated(self):
        self.assertEqual(self.doc["summary"]["request_grants_accept_predicate_or_debit_item"], 7)
        self.assertEqual(self.doc["summary"]["request_grants_accept_extra_debit_not_predicate"], 2)
        self.assertEqual(self.doc["summary"]["request_grants_accept_reward_item"], 1)
        q13 = next(row for row in self.rows if row["target_index"] == 57)
        self.assertEqual(q13["relation"], "request_grants_accept_extra_debit_not_predicate")
        self.assertEqual(q13["item_reference_intersections"]["request_get_vs_accept_delete"], [2431])
        self.assertEqual(q13["item_reference_intersections"]["request_get_vs_accept_predicate"], [])

    def test_quest26_two_station_request_paths_remain_distinct(self):
        same = next(row for row in self.rows if row["target_index"] == 47
                    and row["request"]["script"] == "sainasu/event/event02_1")
        other = next(row for row in self.rows if row["target_index"] == 47
                     and row["request"]["script"] == "sainasu/event/event02_2")
        self.assertEqual(same["relation"], "request_grants_accept_reward_item")
        self.assertEqual(other["relation"], "request_grants_accept_predicate_and_debit_item")
        self.assertEqual(other["request"]["actions"]["GetItem"], ["2415"])
        self.assertEqual(other["accept"]["actions"]["DelItem"], ["2415"])

    def test_multi_create_target_bindings_are_preserved(self):
        self.assertEqual(self.doc["summary"]["npc_binding_pair_count"], 12)
        for row in self.rows:
            self.assertGreaterEqual(len(row["npc_source_binding_pairs"]), 1)
        q34 = next(row for row in self.rows if row["target_index"] == 59)
        self.assertEqual(len(q34["npc_source_binding_pairs"]), 2)

    def test_static_evidence_does_not_promote_runtime_or_completion(self):
        self.assertEqual(self.doc["summary"]["direct_reply_witnesses"], 0)
        self.assertEqual(self.doc["summary"]["service_returns"], 0)
        self.assertEqual(self.doc["summary"]["task_completions"], 0)
        self.assertFalse(self.doc["limits"]["service_return_proven"])
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])


if __name__ == "__main__":
    unittest.main()
