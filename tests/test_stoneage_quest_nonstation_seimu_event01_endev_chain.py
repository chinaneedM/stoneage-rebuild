import unittest

from tools import stoneage_quest_nonstation_seimu_event01_endev_chain as audit


class SeimuEvent01EndevChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()

    def test_three_stages_are_ordered_by_end_flags(self):
        stages = self.doc["stages"]
        self.assertEqual([s["event_number"] for s in stages], [32, 33, 34])
        self.assertEqual(stages[0]["request"]["prerequisites_end_flags"], [4])
        self.assertEqual(stages[1]["request"]["prerequisites_end_flags"], [4, 32])
        self.assertEqual(stages[2]["request"]["prerequisites_end_flags"], [4, 33, 32])
        self.assertEqual([s["accept"]["end_set_flags"] for s in stages], [[32], [33], [34]])

    def test_each_stage_uses_same_request_item_and_distinct_accept_reward(self):
        stages = self.doc["stages"]
        self.assertTrue(all(s["request"]["request_get_item_ids"] == [2603] for s in stages))
        self.assertTrue(all(s["accept"]["accept_del_item_ids"] == [2603] for s in stages))
        self.assertEqual([s["accept"]["accept_get_item_ids"] for s in stages], [[2606], [2605], [2604]])

    def test_endev4_has_two_competing_source_writers(self):
        rows = self.doc["prerequisite_flag_4_candidate_writers"]
        self.assertEqual({r["script"] for r in rows},
                         {"jaruga/event/event04_1", "my/chengren/chengren.arg"})
        self.assertEqual({r["npc_create_bindings"][0]["floor_id"] for r in rows[0:1]}, {10204})
        self.assertEqual({r["npc_create_bindings"][0]["floor_id"] for r in rows[1:2]}, {2000})
        self.assertTrue(self.doc["limits"]["endev4_writer_identity_unresolved"])

    def test_cross_sample_native_callback_pattern_is_not_direct_event32_evidence(self):
        rows = self.doc["controlled_callback_pattern_from_other_pair"]["observed_routes"]
        self.assertEqual(rows[0]["changes"], [["create"], ["insert"], ["take", 3]])
        self.assertEqual(rows[1]["changes"], [["remove"], ["clear", 3], ["finish", 3]])
        self.assertFalse(self.doc["controlled_callback_pattern_from_other_pair"]
                         ["applies_to_event32_33_34_as_direct_observation"])

    def test_static_chain_does_not_promote_player_or_service_success(self):
        limits = self.doc["limits"]
        self.assertFalse(limits["historical_player_reply_proven"])
        self.assertFalse(limits["service_return_proven"])
        self.assertFalse(limits["task_completion_proven"])
        self.assertFalse(limits["player_save_read_or_write"])
        self.assertFalse(limits["gameplay_enabled"])


if __name__ == "__main__":
    unittest.main()
