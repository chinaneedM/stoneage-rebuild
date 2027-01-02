import unittest

from tools import stoneage_quest_nonstation_priority_condition_compatibility as audit


class PriorityConditionCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.rows = cls.doc["entries"]

    def test_all_ten_pairs_are_abstractly_satisfiable(self):
        self.assertEqual(self.doc["summary"]["priority_edges"], 10)
        self.assertEqual(self.doc["summary"]["abstractly_compatible_pairs"], 10)
        for row in self.rows:
            witness = row["hypothetical_compatibility"]
            self.assertTrue(witness["request_condition_satisfied_before_grant"])
            self.assertTrue(witness["accept_condition_satisfied_after_hypothetical_grant"])
            self.assertTrue(witness["accept_flags_are_preexisting_not_written_by_request"])

    def test_required_extra_debit_and_reward_item_roles(self):
        self.assertEqual(self.doc["summary"]["request_supplies_accept_predicate_item"], 7)
        self.assertEqual(self.doc["summary"]["request_supplies_accept_debit_only_item"], 2)
        self.assertEqual(self.doc["summary"]["request_supplies_accept_reward_item"], 1)
        q13 = next(row for row in self.rows if row["target_index"] == 57)
        self.assertEqual(q13["request_supplies_accept_debit_only_item_ids"], [2431])
        self.assertEqual(q13["accept_predicate_item_ids"], [2428, 2429, 2430])

    def test_quest26_cross_station_grant_is_required_item(self):
        row = next(row for row in self.rows if row["target_index"] == 47
                   and row["request_script"] == "sainasu/event/event02_2")
        witness = row["hypothetical_compatibility"]
        self.assertEqual(witness["assumed_successful_request_getitem_ids"], [2415])
        self.assertEqual(witness["hypothetical_post_request_inventory_item_ids"], [2415])
        self.assertEqual(row["request_supplies_accept_predicate_item_ids"], [2415])

    def test_same_station_reward_match_does_not_supply_accept_predicate(self):
        row = next(row for row in self.rows if row["target_index"] == 47
                   and row["request_script"] == "sainasu/event/event02_1")
        self.assertEqual(row["request_supplies_accept_predicate_item_ids"], [])
        self.assertEqual(row["request_supplies_accept_reward_item_ids"], [2414])
        self.assertEqual(row["hypothetical_compatibility"]["hypothetical_pre_request_state"]["inventory_item_ids"], [2415])

    def test_no_runtime_or_completion_promotion(self):
        self.assertEqual(self.doc["summary"]["historical_dispatch_proven"], 0)
        self.assertEqual(self.doc["summary"]["service_returns"], 0)
        self.assertEqual(self.doc["summary"]["task_completions"], 0)
        self.assertFalse(self.doc["limits"]["no_service_dispatch_or_return_proven"] is False)
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])


if __name__ == "__main__":
    unittest.main()
