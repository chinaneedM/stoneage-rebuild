"""Count all matching predicates without assuming a handler or winner."""
import json
import unittest
from unittest.mock import patch

from tools.stoneage_quest_exchange_audit import REPORTS
from tools.stoneage_quest_exchange_comparison import compare


class ExchangeComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = compare()

    def test_base_matrix_and_scope(self):
        base = self.report["base"]
        self.assertEqual(base["states"], 3 * 16 + 3 * 136 + 16)
        self.assertEqual(base["groups"], {
            "all": dict(checks=4368, true=982, any_states=451, multi_states=315),
            "accept": dict(checks=3880, true=906, any_states=429, multi_states=291),
            "message": dict(checks=488, true=76, any_states=61, multi_states=15),
            "explicit_item": dict(checks=1352, true=862, any_states=411, multi_states=279),
            "omitted_item": dict(checks=80, true=44, any_states=28, multi_states=16),
        })
        self.assertEqual(json.loads(json.dumps(self.report)), self.report)
        self.assertEqual(self.report["scope"], "descendant_models_synthetic_only")
        self.assertTrue({"native_section_priority", "native_callback", "implicit_debit_quantity",
                         "actual_delivery", "rollback", "official_deployment"}
                        <= set(self.report["unresolved"]))

    def test_mining_includes_messages_and_omitted_quantities(self):
        mining = self.report["base"]["reports"]["Q08"]
        self.assertEqual(mining["states"], 48)
        self.assertEqual(mining["by_ordinal"], [6, 15, 24, 33, 45])
        self.assertEqual(mining["first_branch_counts"], [105, 9, 6, 3])
        self.assertEqual(mining["hit_sets"], {
            "none": 3, "4": 12, "3,4": 9, "2,3,4": 9, "1,2,3,4": 9, "0,1,2,3,4": 6,
        })

    def test_two_item_grid_and_distinct_certificate_grid(self):
        ranch = self.report["base"]["reports"]["Q17"]
        self.assertEqual(ranch["states"], 408)
        self.assertEqual(ranch["by_ordinal"], [0] * 6 + [315, 273, 234, 0])
        self.assertEqual(ranch["hit_sets"], {
            "none": 18, "6": 81, "7": 6, "8": 36, "6,7": 69, "7,8": 33, "6,7,8": 165,
        })
        extended = self.report["Q17_extended"]
        self.assertEqual(extended["states"], 4050)
        self.assertEqual(extended["by_ordinal"], [540, 675, 450, 675, 900, 1125, 1350, 1620, 810, 2700])
        self.assertEqual(extended["by_hit_count"], [540, 1080, 867, 525, 249, 147, 174, 207, 144, 90, 27])

    def test_held_debit_and_slot_projection(self):
        herbs = self.report["base"]["reports"]["Q28"]
        self.assertEqual(herbs["states"], 16)
        self.assertEqual(herbs["by_ordinal"], [6, 15, 16])
        self.assertEqual(herbs["hit_sets"], {"2": 1, "1,2": 9, "0,1,2": 6})
        examples = self.report["counterexamples"]
        self.assertEqual(examples["Q28_eleven_units"], {
            "single_units": dict(branches=[1, 1, 1], net_slots=-10, allowed=True),
            "stack": dict(branches=[1, 1, 1], net_slots=0, allowed=True),
            "noncarried": dict(branches=[1, -1, 1], net_slots=1, allowed=False),
        })
        self.assertEqual(examples["hypothetical_remaining"], dict(one=10, threshold=1, all=0))

    def test_same_failure_input_and_different_return_handling(self):
        traces = self.report["counterexamples"]["traces"]
        for name, (success, reason, tail) in {
            "Q28_event_add": (False, "add_item_failed",
                              ["post_delete_item_capacity_check", "grant_getitem_checked_return"]),
            "Q28_accept_del": (True, "ok", ["grant_getitem_ignored_return", "recompute_player_parameters"]),
            "Q08_one_freed_slot": (False, "post_delete_item_full", ["post_delete_item_capacity_check"]),
        }.items():
            self.assertEqual(traces[name], dict(success=success, reason=reason, steps=[
                "item_capacity_preflight", "delete_delitem_ignored_return", *tail]))

    def test_rejects_source_drift_and_wrong_branch_results(self):
        with patch.dict(REPORTS, {"28": "0" * 40}), self.assertRaisesRegex(ValueError, "changed report Q28"):
            compare()
        with patch("tools.stoneage_quest_exchange_comparison.evaluate_event_expression", return_value=1):
            with self.assertRaisesRegex(ValueError, "Q08 section"):
                compare()


if __name__ == "__main__":
    unittest.main()
