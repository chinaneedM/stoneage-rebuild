import json
import json
import unittest

from tools import stoneage_quest_request_terminal_post_lineage as audit
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_exchange_audit import ROOT, REC
from tools.stoneage_quest_exchange_audit import ROOT, REC


class TerminalPostLineageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.summary = cls.doc["summary"]
        cls.rows = cls.doc["source_positions"]
        cls.by_position = {
            (row["source_file"], tuple(row["position"])): row
            for row in cls.rows
        }

    def test_reconstructed_inventory_origins_close_all_seventeen_item_slots(self):
        self.assertEqual(self.summary["item_slot_occurrences"], 17)
        self.assertEqual(self.summary["item_origins"], {
            "current_step_inserted": 7,
            "preloaded_input": 6,
            "prior_step_same_trial": 4,
        })
        self.assertEqual(self.summary["unclassified_item_slots"], 0)

    def test_four_empty_inventory_matches_remain_controls_not_item_evidence(self):
        self.assertEqual(self.summary["empty_inventory_state_matches"], 4)
        empty = [row for row in self.rows if row["relation"] == "empty_inventory_state_only"]
        self.assertEqual(len(empty), 4)
        for row in empty:
            self.assertFalse(row["before_reconstructed"])
            self.assertEqual(row["item_origins"], [])
            self.assertEqual(row["after"][0], [])

    def test_route_held_and_offer_are_one_trial_not_three_independent_trials(self):
        route = [row for row in self.rows if row["trial_group"] == "branching:6:route"]
        self.assertEqual(len(route), 3)
        self.assertEqual(
            {row["relation"] for row in route},
            {"current_contact", "same_trial_after_grant"},
        )
        self.assertEqual(
            sum(item["origin"] == "current_step_inserted"
                for row in route for item in row["item_origins"]),
            2,
        )
        self.assertEqual(
            sum(item["origin"] == "prior_step_same_trial"
                for row in route for item in row["item_origins"]),
            4,
        )

    def test_one_item_control_distinguishes_preloaded_slot_from_new_grant(self):
        row = self.by_position[(
            "STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json",
            ("observations", "6", "controls", "one"),
        )]
        self.assertEqual(row["before"][0], [[5, 2414]])
        self.assertEqual(row["after"][0], [[5, 2414], [6, 2414]])
        self.assertEqual(row["item_origins"], [
            {"slot": 5, "item": 2414, "origin": "preloaded_input"},
            {"slot": 6, "item": 2414, "origin": "current_step_inserted"},
        ])

    def test_message_flag_matches_are_preloaded_inputs_without_item_writes(self):
        rows = [row for row in self.rows
                if row["source_file"] == "STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json"]
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row["relation"] == "initial_input" for row in rows))
        self.assertTrue(all(
            all(item["origin"] == "preloaded_input" for item in row["item_origins"])
            for row in rows
        ))
        self.assertEqual(
            {row["target_index"] for row in rows},
            {11, 19, 32},
        )

    def test_trial_groups_deduplicate_sequential_positions(self):
        self.assertEqual(self.summary["trial_groups"], 12)
        self.assertEqual(self.summary["multi_position_trial_groups"], 1)
        self.assertEqual(self.summary["positions_in_multi_position_trial_groups"], 3)
        route_group, = [g for g in self.doc["trial_groups"]
                        if g["trial_group"] == "branching:6:route"]
        self.assertEqual(route_group["source_positions"], 3)

    def test_archived_post_origin_report_matches_the_pinned_generator(self):
        path = ROOT / REC / "STONEAGE-QUEST-TERMINAL-POST-ORIGINS-20261227.json"
        archived = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(archived["schema"], "stoneage.quest.request.terminal-post-origins.r1")
        self.assertEqual(archived["sha256"], "05c5107dd2604ca7ba4b834aec9c0f514c40fb24e8c6bfcbd45cab46e41baa9e")
        self.assertEqual(archived, audit.origins.report())

    def test_archived_lineage_report_matches_the_pinned_generator(self):
        path = ROOT / REC / "STONEAGE-QUEST-TERMINAL-POST-LINEAGE-20261227.json"
        archived = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(archived, self.doc)
        self.assertEqual(
            archived["sha256"],
            "01d55fb79db2c4623ffd6647e905b6982bdb93257ac4c216aa44943bfb16addc",
        )

    def test_report_digest_and_evidence_limits(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))
        self.assertEqual(self.summary["direct_target_replies"], 0)
        self.assertFalse(self.doc["limits"]["post_match_is_direct_reply"])
        self.assertFalse(self.doc["limits"]["continuous_player_session_proven"])
        self.assertFalse(self.doc["limits"]["source_save_readback_proven"])
        self.assertFalse(self.doc["limits"]["service_return_inferred"])
        self.assertFalse(self.doc["limits"]["player_write"])
        self.assertFalse(self.doc["limits"]["gameplay_enabled"])


if __name__ == "__main__":
    unittest.main()
