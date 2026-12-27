import unittest

from tools import stoneage_quest_terminal_source_branch_audit as audit
from tools.stoneage_quest_request_probe import digest


class TerminalSourceBranchAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.targets = {row["opening"]["index"]: row for row in cls.doc["target_branches"]}
        cls.related = {(row["script_path"], row["source_block"]["ordinal"]): row
                       for row in cls.doc["related_accept_branches"]}

    def test_four_opening_only_targets_bind_to_the_exact_source_blocks(self):
        self.assertEqual(list(self.targets), [11, 32, 53, 54])
        self.assertEqual(
            [(self.targets[i]["script_path"], self.targets[i]["source_block"]["ordinal"],
              self.targets[i]["source_block"]["event_number"]) for i in self.targets],
            [
                ("giiru/event/giruev2_1", 1, 27),
                ("jaruga/event/event20_2", 0, 21),
                ("sainasu/event/event10", 1, 10),
                ("sainasu/event/event11", 0, 11),
            ],
        )
        self.assertTrue(all(row["opening"]["status"] == "opening_only" for row in self.targets.values()))
        self.assertTrue(all(row["condition_matches_controlled_opening"] for row in self.targets.values()))

    def test_source_action_order_and_full_end_flags_are_preserved(self):
        expected = {
            11: [("GetItem", "2527"), ("DelItem", "2533"), ("EndSetFlg", "27")],
            32: [("DelItem", "2488"), ("GetItem", "2489"), ("EndSetFlg", "21")],
            53: [("GetItem", "2421"), ("DelItem", "2419"), ("EndSetFlg", "10")],
            54: [("GetItem", "1052"), ("DelItem", "2420"), ("EndSetFlg", "11,12"), ("Charm", "1")],
        }
        for index, row in self.targets.items():
            actions = row["source_actions"]
            self.assertEqual([(a["operation"], a["raw_value"]) for a in actions], expected[index])
        self.assertEqual(self.targets[54]["raw_completion_flags"], [11, 12])
        self.assertEqual(self.targets[11]["raw_completion_flags"], [27])
        self.assertEqual(self.targets[32]["raw_completion_flags"], [21])
        self.assertEqual(self.targets[53]["raw_completion_flags"], [10])

    def test_original_catalogue_projection_omissions_are_explicit(self):
        target11 = self.targets[54]["catalogue_projection"]
        self.assertIn("Charm", target11["missing_or_incomplete_fields"])
        self.assertIn("EndSetFlg_argument_list", target11["missing_or_incomplete_fields"])
        alt10 = self.related[("sainasu/event/event10", 0)]
        alt11 = self.related[("sainasu/event/event11", 1)]
        self.assertIn("EndSetFlg_argument_list", alt10["catalogue_projection"]["missing_or_incomplete_fields"])
        self.assertNotIn("Charm", alt11["catalogue_projection"]["missing_or_incomplete_fields"])

    def test_alternate_event10_and_event11_branches_differ_in_completion_flags(self):
        alt10 = self.related[("sainasu/event/event10", 0)]
        alt11 = self.related[("sainasu/event/event11", 1)]
        self.assertEqual(alt10["condition"]["raw_expression"], "ENDEV=11&NOWEV=10&ITEM=2419")
        self.assertEqual(alt10["raw_completion_flags"], [10, 12])
        self.assertEqual(self.targets[53]["raw_completion_flags"], [10])
        self.assertEqual(alt11["condition"]["raw_expression"], "NOWEV=11&ITEM=2420")
        self.assertEqual(alt11["raw_completion_flags"], [11])
        self.assertEqual(self.targets[54]["raw_completion_flags"], [11, 12])
        self.assertEqual(alt11["source_actions"][-1]["operation"], "Charm")

    def test_adjacent_2744_2745_branch_is_not_misclassified_as_task21_reward(self):
        row = self.related[("jaruga/event/event20_2", 4)]
        self.assertEqual(row["source_block"]["event_number"], -1)
        self.assertEqual(row["condition"]["raw_expression"],
                         "LV>79&ENDEV=20&ENDEV=21&NOWEV=161&ITEM=2744")
        self.assertEqual([(a["operation"], a["raw_value"]) for a in row["source_actions"]],
                         [("GetItem", "2745*1"), ("DelItem", "2744")])
        self.assertEqual(row["raw_completion_flags"], [])

    def test_all_four_npc_create_bindings_are_exact_and_origin_remains_unresolved(self):
        expected = {
            11: (31805, [19, 21], 16062, 4),
            32: (3406, [27, 14], 16017, 6),
            53: (1300, [65, 65], 16206, 6),
            54: (1400, [71, 76], 16203, 4),
        }
        for index, row in self.targets.items():
            npc = row["npc_binding"]
            self.assertEqual((npc["floor_id"], npc["coordinate"], npc["graphic_alias"], npc["direction"]),
                             expected[index])
            self.assertEqual(npc["template_token"], "changeevent")
            self.assertEqual(npc["functionset"], "ExChangeMan")
            self.assertEqual(npc["source_origin_class"], "UNRESOLVED")

    def test_map_grid_bounds_are_not_promoted_to_terrain_or_collision_proof(self):
        for row in self.targets.values():
            self.assertTrue(row["map_validation"]["coordinate_inside_map_grid"])
            self.assertFalse(row["map_validation"]["terrain_collision_and_walkability_verified"])
        by_floor = {row["map_validation"]["floor_id"]: row["map_validation"] for row in self.targets.values()}
        self.assertEqual(by_floor[1300]["map_grid"], {"width": 100, "height": 100})
        self.assertEqual(by_floor[1300]["dat_status"], "SOURCE_MEMBER_PRESENT_CRC_READ_ERROR")
        self.assertEqual(by_floor[1300]["dat_errors"][0]["error"], "File CRC error")
        for floor in (31805, 3406, 1400):
            self.assertEqual(by_floor[floor]["dat_status"], "DECODED_SOURCE_ROW_PRESENT")

    def test_target_items_match_in_both_pinned_itemset_tables(self):
        items = {row["item_id"]: row for row in self.doc["item_crosswalk"]}
        for item_id in (1052, 2419, 2420, 2421, 2488, 2489, 2527, 2533):
            self.assertTrue(items[item_id]["itemset_txt"]["present"])
            self.assertTrue(items[item_id]["itemset0710_txt"]["present"])
            self.assertTrue(items[item_id]["row_hashes_equal"])
        for item_id in (2744, 2745):
            self.assertFalse(items[item_id]["itemset_txt"]["present"])
            self.assertFalse(items[item_id]["itemset0710_txt"]["present"])

    def test_reply_scan_and_provenance_limits_remain_explicit(self):
        scan = self.doc["terminal_reply_scan"]
        self.assertEqual(scan["curated_reply_source_positions"], 425)
        self.assertEqual(scan["exact_five_field_match_links"], 0)
        self.assertEqual(scan["direct_accept_responses"], 0)
        limits = self.doc["limits"]
        self.assertFalse(limits["native_runtime_dispatch_proven"])
        self.assertFalse(limits["actual_npc_dialogue_reply_proven"])
        self.assertFalse(limits["official_retail_build_or_live_server_authenticated"])
        self.assertFalse(limits["two_itemset_tables_same_official_runtime_proven"])
        self.assertFalse(limits["gameplay_enabled"])
        self.assertFalse(limits["player_save_read_or_write"])

    def test_private_package_identities_and_original_rar_boundary(self):
        provenance = self.doc["source_provenance"]
        self.assertEqual(provenance["original_community_rar_sha256"], audit.ORIGINAL_RAR_SHA256)
        self.assertFalse(provenance["original_rar_rehashed_this_run"])
        self.assertEqual(provenance["npc_private_zip"]["sha256"], audit.NPC_PRIVATE_ZIP_SHA256)
        self.assertEqual(provenance["item_private_zip"]["sha256"], audit.ITEM_PRIVATE_ZIP_SHA256)
        self.assertFalse(provenance["itemset_sources"]["same_official_runtime_deployment_authenticated"])

    def test_report_digest_is_stable(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
