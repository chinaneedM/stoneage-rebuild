import unittest
from collections import Counter

from tools import stoneage_quest_service_operand_crosswalk as crosswalk


class ServiceOperandCrosswalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = crosswalk.report()

    def test_all_241_stops_have_exact_original_section_and_command(self):
        r = self.report
        rows = r["rows"]
        self.assertEqual(r["target_groups"], 241)
        self.assertEqual(len(rows), 241)
        self.assertEqual(len({(x["script"], x["ordinal"], x["group"]) for x in rows}), 241)
        self.assertEqual(Counter(x["service"] for x in rows),
                         {"roster_check": 78, "random_item": 76, "transfer": 70, "add_pet": 17})
        for x in rows:
            self.assertEqual(x["event_type"], "ACCEPT")
            self.assertEqual(x["command_occurrences"], 1)
            self.assertEqual(len(x["section_sha256"]), 64)
            self.assertEqual(len(x["source_file_sha256"]), 64)
            self.assertEqual(len(x["condition_sha256"]), 64)
            self.assertEqual(len(x["operand_sha256"]), 64)
            self.assertFalse(x["service_return_observed"])
            self.assertFalse(x["destination_observed"])
            self.assertFalse(x["player_write"])
            self.assertFalse(x["task_completion"])

    def test_original_private_source_replay_fills_all_77_missing_sections(self):
        coverage = self.report["detail_coverage"]
        self.assertEqual(coverage["original_replay_source_sections"], 77)
        self.assertEqual(coverage["original_replay_details_added"]
                         + coverage["original_replay_details_overlapped"], 77)
        self.assertEqual(coverage["original_replay_details_overlapped"], 0)
        rows = [x for x in self.report["rows"]
                if x["detail_source"] == "ORIGINAL-SOURCE-REPLAY-R1"]
        self.assertGreaterEqual(len(rows), 77)
        for row in rows:
            self.assertIn(row["command"], ("GetRandItem", "GetPet", "DelPet", "NpcWarp"))
            self.assertEqual(row["event_type"], "ACCEPT")
            self.assertTrue(row["operand_source_line"] > 0)
            self.assertEqual(len(row["operand_source_line_sha256"]), 64)
            self.assertFalse(row["service_return_observed"])
            self.assertFalse(row["player_write"])
            self.assertFalse(row["task_completion"])

    def test_o70_delpet_source_fills_the_missing_exact_roster_detail(self):
        coverage = self.report["detail_coverage"]
        self.assertEqual(coverage["o70_delpet_source_sections"], 23)
        self.assertEqual(coverage["o70_delpet_details_added"] + coverage["o70_delpet_details_overlapped"], 23)
        rows = [x for x in self.report["rows"]
                if (x["script"], x["ordinal"]) == ("extra/event/M_1000", 0)]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["detail_source"], "O70")
        self.assertEqual(row["service"], "roster_check")
        self.assertEqual(row["command"], "DelPet")
        self.assertEqual(row["event_number"], -1)
        self.assertEqual(row["condition_sha256"],
                         "3ac0df01b7e4227546ac087dcc9b51a76b3dcd0f2829afde21091f87320ca10c")
        self.assertEqual(row["source_file_sha256"],
                         "e562e1ef3cf56031c49af5b5bc5b6a1a4e79947c867f687d3594be7a32e775d4")
        self.assertEqual(row["operand_count"], 1)
        self.assertEqual(row["operand_shape"], "PET_CONDITION_OPERAND")
        self.assertEqual(row["operand_source_line"], 10)
        self.assertEqual(row["operand_source_line_sha256"],
                         "c9331f9bf7b869513913bc576e85464e534a8af81d5e19986777f46c910a8c1b")
        self.assertEqual(row["operand_numeric_literals"], [0, 113, 2, 0, 114, 2])
        self.assertFalse(row["service_return_observed"])
        self.assertFalse(row["player_write"])
        self.assertFalse(row["task_completion"])
        random_rows = [x for x in self.report["rows"]
                       if (x["script"], x["ordinal"], x["service"])
                       == ("extra/event/M_1000", 4, "random_item")]
        self.assertEqual(len(random_rows), 1)
        random_row = random_rows[0]
        self.assertEqual(random_row["detail_source"], "O70")
        self.assertEqual(random_row["command"], "GetRandItem")
        self.assertEqual(random_row["operand_source_line"], 55)
        self.assertEqual(random_row["operand_source_line_sha256"],
                         "cce0d720166c3a2a8d5e8e7ce112b0fc31e38fa890954fa9bdc9b53e36467ad4")
        self.assertEqual(random_row["operand_shape"], "COMMA_NUMERIC_ID_LIST")
        self.assertEqual(random_row["candidate_id_lists"], [list(range(13061, 13074))])
        self.assertTrue(random_row["itemset_candidate_source_verified"])

    def test_hougyoku_event45_warpnpc_joins_its_exact_original_source_bridge(self):
        coverage = self.report["detail_coverage"]
        self.assertEqual(coverage["hougyoku_warp_source_sections"], 1)
        self.assertEqual(coverage["hougyoku_warp_details_added"]
                         + coverage["hougyoku_warp_details_overlapped"], 1)
        rows = [x for x in self.report["rows"]
                if (x["script"], x["ordinal"], x["service"])
                == ("extra/event/hougyoku", 0, "transfer")]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["detail_source"], "INTEGRATION64")
        self.assertEqual(row["event_number"], 45)
        self.assertEqual(row["command"], "NpcWarp")
        self.assertEqual(row["operand_source_line"], 14)
        self.assertEqual(row["operand_source_line_sha256"],
                         "36deac718930bbdd9d1a82ada81999ff4ea5317906e134838af46d0cf400446f")
        self.assertEqual(row["operand_shape"], "FLOOR_X_Y_LIST")
        self.assertEqual(row["warp_candidate_points"],
                         [[[4000, 53, 101], [2000, 44, 39],
                           [5105, 14, 3], [6000, 58, 44]]])
        self.assertFalse(row["player_destination_verified"])
        self.assertFalse(row["npc_position_effect_verified"])
        self.assertFalse(row["service_return_observed"])
        self.assertFalse(row["task_completion"])

    def test_prior_compiled_stop_trials_are_joined_once_without_inventing_returns(self):
        r = self.report
        self.assertEqual(r["prior_compiled_stop_overlap"],
                         {"roster_check": 12, "random_item": 34, "add_pet": 17})
        self.assertEqual(r["prior_debit_observations"],
                         {"not_entered": 32, "slot_cleared": 26, "returned_without_clear": 5})
        joined = [x for x in r["rows"] if x["prior_compiled_stop"] is not None]
        self.assertEqual(len(joined), 63)
        self.assertEqual(sum(x["prior_compiled_stop"]["phase_count"] for x in joined), 261)
        expected = {"roster_check": "_NPC_PetLvCheckType2", "random_item": "_NPC_RandItemGet", "add_pet": "_NPC_EventAddPet"}
        for x in joined:
            prior = x["prior_compiled_stop"]
            self.assertEqual(prior["stop"], expected[x["service"]])
            self.assertEqual(len(prior["scans_sha256"]), 64)
            self.assertFalse(prior["service_return_observed"])
            self.assertFalse(prior["post_state_observed"])

    def test_four_message_getpet_service_stops_are_separate_from_accept_scope(self):
        import json
        from tools import stoneage_quest_exchange_audit as audit
        path = audit.ROOT / audit.REC / "STONEAGE-QUEST-MESSAGE-GETPET-SERVICE-STOPS-20270101.json"
        raw = path.read_bytes()
        self.assertEqual(audit.git_blob(raw), "29a4ec5efa8833ab81dbf61d21848b3cd380d90d")
        receipt = json.loads(raw)
        self.assertEqual(receipt["summary"],
                         {"message_sections": 4, "primary_service_stops": 4,
                          "alternate_with17": 1, "service_returns": 0,
                          "pre_service_mutations_observed": 0})
        rows = receipt["entries"]
        self.assertEqual(len(rows), 4)
        self.assertEqual({x["script"] for x in rows},
                         {"jaruga/event/oev_ed1", "jaruga/event/oev_edb",
                          "sainasu/event/oev_edc", "sainasu/event/oev_edd"})
        for row in rows:
            self.assertEqual(row["kind"], "MESSAGE")
            self.assertEqual(row["primary_stop"], "_NPC_EventAddPet")
            self.assertEqual(len(row["get_pet"]), len(row["enemy_template_ids"]))
            self.assertFalse(row["service_return_observed"])
            self.assertFalse(row["player_write_observed"])
            self.assertFalse(row["task_completion_observed"])
        self.assertEqual(rows[1]["get_pet"].count(482), 2)
        self.assertEqual(rows[1]["enemy_template_ids"].count(175), 2)
        self.assertEqual([x["message_debit_observation_index"] for x in rows], [33, 34, 71, 72])
        self.assertEqual(rows[0]["get_pet"], [358, 96, 328, 309, 365])
        self.assertEqual(rows[1]["get_pet"], [338, 360, 366, 482, 482, 78])
        self.assertEqual(rows[2]["get_pet"], [48, 94, 350, 482])
        self.assertEqual(rows[3]["get_pet"], [76, 309, 361, 96])
        self.assertEqual(receipt["source_reaccess"]["archive_sha256"],
                         "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f")
        self.assertEqual(receipt["source_reaccess"]["archive_members"], 2205)
        self.assertTrue(receipt["source_reaccess"]["all_member_crc_passed"])
        layouts = receipt["source_field_layout"]
        self.assertEqual([(x["script"], x["ordinal"]) for x in layouts],
                         [("jaruga/event/oev_ed1", 0), ("jaruga/event/oev_edb", 0),
                          ("sainasu/event/oev_edc", 0), ("sainasu/event/oev_edd", 1)])
        expected_fields = ["NomalWindowMsg", "ItemFullMsg", "PetFullMsg", "DelItem", "GetRandItem", "GetPet"]
        for layout in layouts[:3]:
            self.assertEqual([x[0] for x in layout["standalone_fields"]], expected_fields)
            self.assertEqual(layout["inline_field_tokens"], [])
        last = layouts[3]
        self.assertEqual([x[0] for x in last["standalone_fields"]],
                         ["NomalWindowMsg", "ItemFullMsg", "DelItem", "GetRandItem", "GetPet"])
        self.assertEqual(last["inline_field_tokens"], [{
            "field": "PetFullMsg", "embedded_in": "ItemFullMsg", "physical_line": 24,
            "line_bytes": 159,
            "line_sha256": "f5e662d1b7247bbbd7111b17c730f3cbe98d279773158319d66e24b2c6a13e54"
        }])
        independent = receipt["message_openings_independent_sample"]
        self.assertEqual((independent["callsite"], independent["return_address"],
                          independent["mode_argument"], independent["event_flag_path"]),
                         ("0x4b0d90", "0x4b0d95", 1, "skipped"))
        self.assertIn("caller 4b0d95", independent["service_stop_signature"])
        source_path = audit.ROOT / "tools/stoneage_quest_request_message_openings.py"
        self.assertEqual(audit.git_blob(source_path.read_bytes()),
                         "fad9a4c28d8c19f83b05e07aeeb737509dd0e89d")
        self.assertEqual(independent["service_signature_source_git_blob"],
                         "fad9a4c28d8c19f83b05e07aeeb737509dd0e89d")
        for row in rows:
            conditional = row["candidate_selection_if_first_free_slot_index_zero"]
            self.assertTrue(conditional["first_candidate_excluded"])
            self.assertFalse(conditional["actual_first_free_slot_index_observed"])
            self.assertFalse(conditional["random_selection_observed"])
            self.assertEqual(conditional["candidate_instance_ids"], row["get_pet"][1:])
            self.assertEqual(conditional["candidate_template_ids"], row["enemy_template_ids"][1:])
        pet10_path = audit.ROOT / audit.REC / "STONEAGE-PET-MODULE-10-ORIGINAL-MIXED25-SERVER-TABLES-R1.json"
        pet10_raw = pet10_path.read_bytes()
        self.assertEqual(audit.git_blob(pet10_raw), "25a37aeb134fb180e322e7dc335029b7374452d8")
        pet10 = json.loads(pet10_raw)
        instances = {int(x[1]): x for x in pet10["source_rows"]["enemy.txt"]}
        templates = {int(x[1]): x for x in pet10["source_rows"]["enemybase.txt"]}
        for row in rows:
            self.assertEqual([x["instance_id"] for x in row["pet_instance_template_rows"]], row["get_pet"])
            for candidate in row["pet_instance_template_rows"]:
                instance = instances[candidate["instance_id"]]
                template = templates[int(instance[2])]
                self.assertEqual(candidate["instance_line"], instance[0])
                self.assertEqual(candidate["template_id"], instance[2])
                self.assertEqual(candidate["template_line"], template[0])
                self.assertEqual(candidate["instance_row_sha256"], instance[4])
                self.assertEqual(candidate["template_row_sha256"], template[-1])
        debit_path = audit.ROOT / audit.REC / "STONEAGE-QUEST-REQUEST-MESSAGE-DEBITS-20261226.json"
        self.assertEqual(audit.git_blob(debit_path.read_bytes()),
                         "a28594d7546c1ead6a930aee79ba2b5fdba15d13")
        self.assertFalse(receipt["limits"]["these_are_accept_task_groups"])
        self.assertFalse(receipt["caller_binding"]["message_stop_to_caller_mapping_verified"])
        self.assertFalse(receipt["caller_binding"]["message_mode_values_verified"])
        self.assertFalse(receipt["compiled_candidate_selection"]["out_of_range_possible_for_these_four_lists"])
        self.assertTrue(receipt["compiled_candidate_selection"]["first_candidate_excluded"])
        for row in rows:
            self.assertEqual(row["getpet_selectable_candidate_ids"], row["get_pet"][1:])

    def test_report_keeps_message_getpet_stops_outside_241_accept_groups(self):
        r = self.report
        self.assertEqual(r["target_groups"], 241)
        self.assertEqual(r["services"]["add_pet"], 17)
        self.assertEqual(r["message_getpet_summary"]["message_sections"], 4)
        self.assertEqual(r["message_getpet_summary"]["primary_service_stops"], 4)
        self.assertEqual(r["message_getpet_summary"]["service_returns"], 0)
        self.assertEqual(r["message_getpet_receipt_git_blob"],
                         "828d4d883f125e05f690e949c7574663a35b61d8")
        self.assertEqual(len(r["message_getpet_entries"]), 4)
        self.assertEqual({x["kind"] for x in r["message_getpet_entries"]}, {"MESSAGE"})

    def test_all_17_task_getpet_service_stops_keep_single_id_operands_in_source_order(self):
        rows = [x for x in self.report["rows"] if x["service"] == "add_pet"]
        self.assertEqual(len(rows), 17)
        for row in rows:
            self.assertGreaterEqual(row["operand_count"], 1)
            self.assertEqual(row["operand_shape"], "NUMERIC_ID_SINGLE")
            self.assertEqual(len(row["candidate_id_lists"]), row["operand_count"])
            self.assertEqual(len(row["pet_instance_candidates"]), row["operand_count"])
            for values, candidates in zip(row["candidate_id_lists"], row["pet_instance_candidates"], strict=True):
                self.assertEqual(len(values), 1)
                self.assertEqual(len(candidates), 1)
                self.assertTrue(candidates[0]["resolved"])

    def test_service_command_names_are_not_interchangeable(self):
        expected = {"roster_check": "DelPet", "random_item": "GetRandItem",
                    "transfer": "NpcWarp", "add_pet": "GetPet"}
        for row in self.report["rows"]:
            self.assertEqual(row["command"], expected[row["service"]])

    def test_operand_shapes_remain_candidates_not_destinations_or_rewards(self):
        for row in self.report["rows"]:
            if row["service"] == "transfer":
                self.assertIn(row["operand_shape"], ("FLOOR_X_Y_LIST", "UNPARSED"))
                self.assertIsNone(row["candidate_id_lists"])
            elif row["service"] in ("random_item", "add_pet"):
                self.assertIn(row["operand_shape"], ("NUMERIC_ID_SINGLE", "COMMA_NUMERIC_ID_LIST", "UNPARSED"))
                self.assertIsNone(row["warp_candidate_points"])
            else:
                self.assertEqual(row["operand_shape"], "PET_CONDITION_OPERAND")
            self.assertFalse(row["player_destination_verified"])
            self.assertFalse(row["npc_position_effect_verified"])
            if row["operand_shape"] == "COMMA_NUMERIC_ID_LIST":
                self.assertEqual(len(row["candidate_id_lists"]), row["operand_count"])
                self.assertTrue(all(type(n) is int for group in row["candidate_id_lists"] for n in group))
            if row["operand_shape"] == "FLOOR_X_Y_LIST":
                self.assertEqual(len(row["warp_candidate_points"]), row["operand_count"])
                self.assertTrue(all(len(point) == 3 for group in row["warp_candidate_points"] for point in group))

    def test_original_npcwarp_declaration_census_accounts_for_positive_event45(self):
        import json
        from tools import stoneage_quest_exchange_audit as audit
        path = audit.ROOT / audit.REC / "STONEAGE-QUEST-NPCWARP-ORIGINAL-DECLARATION-CENSUS-20270101.json"
        raw = path.read_bytes()
        self.assertEqual(audit.git_blob(raw), "4a45bf9f907308491b88aa5a525f9660b881b019")
        receipt = json.loads(raw)
        self.assertEqual(receipt["source"]["sha256"],
                         "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f")
        self.assertEqual(receipt["census"]["source_event_sections_with_npcwarp"], 76)
        self.assertEqual(receipt["census"]["event_numbers"], {"-1": 75, "45": 1})
        self.assertEqual(receipt["census"]["coordinate_occurrences"], 477)
        self.assertEqual(receipt["census"]["unique_coordinate_triples"], 109)
        self.assertEqual(receipt["census"]["canonical_rows_sha256"],
                         "58c5fbb2284af209448495ff7ba52721a993a32185542732a515b6654fc660e2")
        self.assertEqual(receipt["positive_numbered_section"]["script"], "extra/event/hougyoku")
        self.assertEqual(receipt["positive_numbered_section"]["ordinal"], 0)
        self.assertEqual(receipt["positive_numbered_section"]["event_number"], 45)
        self.assertFalse(receipt["limits"]["NpcWarp_service_executed"])
        floor_join = receipt["client_DAT_floor_join"]
        self.assertEqual(floor_join["counts"],
                         {"candidate_floor_ids": 25, "matched_exact_DAT": 21,
                          "unresolved_exact_DAT": 4, "unresolved_but_MAP_exists": 1})
        self.assertEqual({x["floor"] for x in floor_join["matched_DAT_floors"]},
                         set(receipt["census"]["unique_floor_ids"]) -
                         {x["floor"] for x in floor_join["unresolved_floors"]})
        self.assertEqual([x["floor"] for x in floor_join["unresolved_floors"]], [200, 500, 6000, 7777])
        self.assertTrue(floor_join["unresolved_floors"][2]["exact_MAP"])
        self.assertFalse(floor_join["limits"]["walkability_checked"])
        extent = receipt["coordinate_extent_check"]
        self.assertEqual(extent["matched_DAT_point_occurrences"], 451)
        self.assertEqual(extent["matched_DAT_points_within_declared_geometry"], 451)
        self.assertEqual(extent["matched_DAT_points_outside_declared_geometry"], 0)
        self.assertEqual(extent["one_based_coordinate_points_within_declared_geometry"], 451)
        self.assertEqual(extent["one_based_coordinate_points_outside_declared_geometry"], 0)
        self.assertEqual(extent["points_on_unresolved_floors"], 26)
        self.assertFalse(extent["limits"]["collision_checked"])

    def test_npcwarp_70_groups_join_existing_69_transfer_prefix_trials_without_destination(self):
        r = self.report
        self.assertEqual(r["transfer_prefix_overlap"], 69)
        self.assertEqual(len(r["transfer_prefix_unmatched"]), 1)
        self.assertGreaterEqual(r["transfer_prefix_unmatched"][0]["event_number"], 0)
        self.assertEqual(r["transfer_prefix_unmatched"][0]["event_number"], 45)
        self.assertEqual((r["transfer_prefix_unmatched"][0]["script"],
                          r["transfer_prefix_unmatched"][0]["ordinal"]),
                         ("extra/event/hougyoku", 0))
        self.assertEqual(len({(x["script"], x["ordinal"], x["group"])
                              for x in r["transfer_prefix_unmatched"]}),
                         len(r["transfer_prefix_unmatched"]))
        joined = [x for x in r["rows"] if x["service"] == "transfer" and x["transfer_prefix"]]
        self.assertEqual(len(joined), r["transfer_prefix_overlap"])
        for row in joined:
            self.assertEqual(row["transfer_prefix"]["stop"], "_NPC_EventWarpNpc")
            self.assertEqual(set(row["transfer_prefix"]["result_tags"]), {"ordinary", "factory", "insert"})
            self.assertFalse(row["player_destination_verified"])
            self.assertFalse(row["npc_position_effect_verified"])

    def test_npcwarp_coordinate_inventory_is_not_a_player_portal_graph(self):
        rows = [x for x in self.report["rows"] if x["service"] == "transfer"]
        self.assertEqual(len(rows), 70)
        points = [p for row in rows for group in (row["warp_candidate_points"] or []) for p in group]
        self.assertEqual(len(points), self.report["operand_inventory"]["transfer"]["point_occurrences"])
        self.assertTrue(all(len(p) == 3 and all(type(v) is int and v >= 0 for v in p)
                            for p in points))
        floors = sorted({p[0] for p in points})
        self.assertEqual(floors, self.report["operand_inventory"]["transfer"]["unique_floor_ids"])
        self.assertGreaterEqual(len(floors), 1)
        for row in rows:
            self.assertFalse(row["player_destination_verified"])
            self.assertFalse(row["npc_position_effect_verified"])
            self.assertFalse(row["task_completion"])

    def test_original_gmsv_getpet_function_window_is_pinned_to_verified_pe_sections(self):
        from pathlib import Path
        import json
        from tools import stoneage_quest_exchange_audit as audit
        path = audit.ROOT / audit.REC / "STONEAGE-QUEST-GETPET-NATIVE-FUNCTION-STATIC-20270101.json"
        raw = path.read_bytes()
        self.assertEqual(audit.git_blob(raw), "bba04effe6aefe7b2d4ae79e9dcf10b2db58232b")
        receipt = json.loads(raw)
        fn = receipt["function"]
        self.assertEqual((fn["start_va"], fn["end_va_exclusive"], fn["bytes"]),
                         ("0x4abba0", "0x4abff0", 1104))
        self.assertEqual(fn["sha256"],
                         "faa7c7d003cd455bb76512e429a77726a25ae8530f67cfa72954426fd24de60d")
        self.assertEqual((fn["instructions"], fn["direct_calls"], fn["branch_instructions"]),
                         (307, 33, 19))
        helper = receipt["delimiter_helper"]
        self.assertEqual((helper["start_va"], helper["end_va_exclusive"], helper["bytes"]),
                         ("0x407090", "0x407350", 704))
        self.assertEqual(helper["sha256"],
                         "f54335e65300d7a1325d43902a0e8db54cc33813e77c48eef84f1f44a4e43ba4")
        self.assertTrue(helper["observed_index_semantics"]["zero_based"])
        self.assertTrue(helper["inference"]["first_candidate_excluded_for_comma_lists"])
        self.assertFalse(helper["inference"]["applies_to_single_value_task_stops"])
        self.assertEqual(helper["inference"]["candidate_scan_initial_index"],
                         "first free player pet slot index s")
        self.assertIn("if s>N", helper["inference"]["out_of_range_condition"])
        self.assertEqual(receipt["function"]["direct_call_symbol_basis"]["0x407090"],
                         "_getStringFromIndexWithDelim_body")
        self.assertEqual(receipt["function"]["direct_call_symbol_basis"]["0x46d470"],
                         "_ENEMY_createPetFromEnemyIndex")
        self.assertEqual(receipt["function"]["symbol_receipt_git_blob"],
                         "2a45004916ed0f41c37d2c49f48db79127bba289")
        symbol_path = audit.ROOT / "research/pets/PET-HIGH-FIRST-54-EGG-ROLE-AND-FUNCTION-ACCEPTED-R1.json"
        self.assertEqual(audit.git_blob(symbol_path.read_bytes()),
                         "2a45004916ed0f41c37d2c49f48db79127bba289")
        self.assertEqual(receipt["callers"][0]["callsite"], "0x4adb56")
        self.assertEqual(receipt["callers"][0]["caller_window_sha256"],
                         "a860ca8a107e2ca150c5e09cbf139ed383260c269cb1130860457433644f4ff6")
        self.assertEqual(receipt["callers"][1]["callsite"], "0x4b0d90")
        self.assertEqual(receipt["callers"][1]["caller_window_sha256"],
                         "26b8d7274fa97b39f715760f8bad1aa1cfee57aea329452f7b485da80ab47354")
        self.assertEqual((receipt["callers"][0]["mode_argument"], receipt["callers"][0]["event_flag_path"]),
                         (0, "entered"))
        self.assertEqual((receipt["callers"][1]["mode_argument"], receipt["callers"][1]["event_flag_path"]),
                         (1, "skipped"))
        self.assertEqual(receipt["function"]["fourth_argument_control"]["zero_branch_target"], "0x4abf95")
        self.assertEqual(receipt["function"]["fourth_argument_control"]["nonzero_branch_target"], "0x4abf77")
        self.assertEqual(receipt["callers"][0]["args"]["mode"], 0)
        self.assertEqual(receipt["callers"][0]["on_return_true"], "0x4ad3d9")
        self.assertEqual(receipt["callers"][0]["on_return_false"], "0x4adb63 then 0x4ad259")
        self.assertEqual(receipt["callers"][1]["args"]["mode"], 1)
        self.assertEqual(receipt["callers"][1]["on_return_true"], "0x4b0d9d")
        self.assertEqual(receipt["callers"][1]["on_return_false"], "0x4b1587")
        sequence = receipt["callers"][0]["post_service_static_sequence"]
        self.assertEqual([x["literal"] for x in sequence if "literal" in x],
                         ["DelItem", "GetRandItem"])
        self.assertFalse(receipt["limits"]["post_service_delitem_execution_observed"])
        self.assertFalse(receipt["limits"]["post_service_randitem_execution_observed"])
        targets = set(fn["direct_call_targets"])
        self.assertTrue({"0x46a210", "0x46a100", "0x46d470", "0x55af70", "0x55b030", "0x55afe0"} <= targets)
        self.assertTrue(all(v["matched_prior_qualified_section"]
                            for v in receipt["pe_file_backed_sections"].values()))
        prior_path = audit.ROOT / "research/recovered/STONEAGE-STAGE-A-WORLD37-R2A-ORIGINAL-COMPILED-CAPTURE-TAIL-STATIC-R1.json"
        self.assertEqual(audit.git_blob(prior_path.read_bytes()),
                         "1c375275ad814472de2b93182cd7bb56ffc7483d")
        self.assertEqual(receipt["prior_section_qualification_receipt"]["git_blob"],
                         "1c375275ad814472de2b93182cd7bb56ffc7483d")
        prior = json.loads(prior_path.read_text())
        prior_sections = prior["source_qualification"]["four_file_backed_section_sha256_equal_previously_independently_verified_WORLD34_R2_R3"]
        for name, section in receipt["pe_file_backed_sections"].items():
            self.assertEqual(section["sha256"], prior_sections[name])
        self.assertFalse(receipt["gmsv_member"]["full_member_sha_pass_this_turn"])
        self.assertFalse(receipt["limits"]["function_executed"])
        self.assertFalse(receipt["limits"]["service_return_observed"])

    def test_full_npc_archive_getpet_join_receipt_is_pinned_and_bounded(self):
        from pathlib import Path
        import json
        from tools import stoneage_quest_exchange_audit as audit
        path = audit.ROOT / audit.REC / "STONEAGE-QUEST-GETPET-INSTANCE-TABLE-JOIN-20270101.json"
        raw = path.read_bytes()
        self.assertEqual(audit.git_blob(raw), "e7cfeb705f8061ab5c161bf37b6768e7ab2de8cb")
        receipt = json.loads(raw)
        scan = receipt["full_npc_zip_scan"]
        self.assertEqual(scan["getpet_numeric_occurrences"], 43)
        self.assertEqual(scan["unique_instance_ids"], 36)
        self.assertEqual(scan["sections_with_getpet"], 28)
        self.assertEqual(scan["accept_sections_with_getpet"], 23)
        self.assertEqual(scan["accept_parameter_occurrences"], 24)
        self.assertEqual(scan["comma_list_sections"], 4)
        self.assertTrue(scan["all_comma_list_sections_are_message_type"])
        self.assertTrue(scan["all_43_matched_enemy_txt_field3"])
        self.assertTrue(scan["all_43_instance_template_refs_matched_enemybase_txt"])
        self.assertEqual(scan["unresolved_occurrences"], 0)
        self.assertFalse(receipt["limits"]["service_return_observed"])
        self.assertFalse(receipt["limits"]["pet_award_verified"])
        self.assertFalse(receipt["limits"]["task_completion_verified"])

    def test_getpet_literals_join_to_original_enemy_instance_and_template_tables(self):
        rows = [x for x in self.report["rows"] if x["service"] == "add_pet"]
        self.assertEqual(len(rows), 17)
        by_instance = {}
        for row in rows:
            for group in row["pet_instance_candidates"]:
                for candidate in group:
                    self.assertTrue(candidate["resolved"], candidate)
                    by_instance[candidate["instance_id"]] = candidate["template_id"]
        self.assertEqual(by_instance[44], 63)
        self.assertEqual(by_instance[47], 72)
        exact = {c["instance_id"]: c for row in rows for group in row["pet_instance_candidates"]
                 for c in group if c["resolved"] and c["instance_id"] in (44, 47)}
        self.assertEqual((exact[44]["instance_line"], exact[44]["template_line"]), (32, 63))
        self.assertEqual((exact[47]["instance_line"], exact[47]["template_line"]), (35, 72))
        self.assertEqual(exact[44]["instance_row_sha256"],
                         "dc4dc0802da9b0eefedc5070b2a35af0a40b778b660782e69791046e39bc3a5e")
        self.assertEqual(exact[47]["instance_row_sha256"],
                         "333c3e609d3d53adbfae0c552746ad736f02f6c46a20e6880ba84aac9a3968bb")
        for row in rows:
            self.assertEqual(len(row["pet_instance_candidates"]), row["operand_count"])
            for group in row["pet_instance_candidates"]:
                for candidate in group:
                    if candidate["resolved"]:
                        self.assertEqual(len(candidate["instance_row_sha256"]), 64)
                        self.assertEqual(len(candidate["template_row_sha256"]), 64)
        # This table join is a candidate namespace resolution, never a grant.
        for row in rows:
            self.assertFalse(row["service_return_observed"])
            self.assertFalse(row["task_completion"])

    def test_all_76_randitem_service_groups_bind_to_39_observed_source_sections(self):
        summary = self.report["getranditem_source_join"]
        self.assertEqual(summary["service_groups"], 76)
        self.assertEqual(summary["source_sections"], 39)
        self.assertEqual(summary["source_candidate_occurrences"], 859)
        self.assertEqual(summary["source_census_sections"], 55)
        self.assertEqual(summary["source_census_accept_sections"], 51)
        self.assertEqual(summary["unrepresented_accept_sections"], 12)
        self.assertEqual(summary["unmatched_accept_candidate_occurrences"], 154)
        self.assertEqual(summary["message_source_sections"], 4)
        self.assertEqual(summary["message_candidate_occurrences"], 40)
        self.assertEqual(summary["source_candidate_occurrences"] + summary["unmatched_accept_candidate_occurrences"] + summary["message_candidate_occurrences"], 1053)
        self.assertEqual(summary["source_row_candidate_occurrences"], 1053)
        self.assertEqual(summary["census_candidate_occurrences"], 1040)
        self.assertEqual(summary["candidate_occurrence_delta"], 13)
        self.assertEqual(summary["itemset_source_verified_groups"], 76)
        self.assertEqual(summary["source_itemset_table_sha256"],
                         "a415e78f9aab2e5ea5ca92ecb7430253f7be1ba7c876d6b0bb6d067b1b466688")
        self.assertEqual(summary["source_candidate_ids_sha256"],
                         "68886d6878d5f241ddef9ba9b74440775cd390a40a8f0f00305d69ac359ed19e")
        self.assertEqual(summary["source_sections_sha256"],
                         "c5712f62c9f900f3eea36d30d056d1aa4c35e33078318b13f8323451eebaf1cd")
        rows = [x for x in self.report["rows"] if x["service"] == "random_item"]
        self.assertEqual(len(rows), 76)
        self.assertTrue(all(x["itemset_candidate_source_verified"] for x in rows))
        malformed = [x for x in rows if x["script"] == "quiz/equiz_03" and x["ordinal"] == 0]
        self.assertTrue(malformed)
        self.assertTrue(all(x["operand_shape"] == "UNPARSED" for x in malformed))

    def test_operand_inventory_is_only_a_source_literal_summary(self):
        inventory = self.report["operand_inventory"]
        for service in ("add_pet", "random_item"):
            row = inventory[service]
            self.assertLessEqual(row["parseable_groups"], row["groups"])
            self.assertGreaterEqual(row["candidate_occurrences"], row["unique_candidate_ids"])
            self.assertEqual(len(row["candidate_ids_sha256"]), 64)
        transfer = inventory["transfer"]
        self.assertLessEqual(transfer["parseable_groups"], transfer["groups"])
        self.assertEqual(transfer["unique_floor_ids"], sorted(set(transfer["unique_floor_ids"])))
        self.assertEqual(len(transfer["points_sha256"]), 64)

    def test_duplicate_or_moved_target_rejected_by_source_binding(self):
        # Exact source hashes and script/section identity are required before
        # a target is admitted; the production report is the positive control.
        rows = self.report["rows"]
        self.assertEqual(len({(r["script"], r["ordinal"], r["group"], r["section_sha256"])
                              for r in rows}), 241)


    def test_getranditem_candidates_join_selected_original_itemset_without_runtime_claims(self):
        import json
        from tools import stoneage_quest_exchange_audit as audit

        path = audit.ROOT / audit.REC / "STONEAGE-QUEST-GETRANDITEM-ITEMSET-JOIN-20270101.json"
        raw = path.read_bytes()
        self.assertEqual(audit.git_blob(raw), "3be7a02b22e5b9b970523858f6264fb154c0f730")
        receipt = json.loads(raw)
        source = receipt["source"]
        self.assertEqual(source["npc_zip"]["sha256"],
                         "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f")
        self.assertEqual(source["item_catalog_zip"]["sha256"],
                         "cb88d0a837686edae507910bdc11fcf6abb35df9aa43819fd80c741c51b755aa")
        selected = source["selected_item_table"]
        self.assertEqual((selected["path"], selected["bytes"], selected["sha256"], selected["rows"]),
                         ("gmsv/data/itemset.txt", 3392473,
                          "a415e78f9aab2e5ea5ca92ecb7430253f7be1ba7c876d6b0bb6d067b1b466688", 13254))
        setup = source["setup_selection"]
        self.assertEqual([setup[k] for k in ("itemset3file", "itemset4file", "itemset5file", "itemset6file")],
                         ["data/itemset.txt"] * 4)
        census = receipt["census"]
        self.assertEqual(census["source_sections"], 55)
        self.assertEqual(census["types"], {"ACCEPT": 51, "MESSAGE": 4})
        self.assertEqual((census["numeric_candidate_occurrences"], census["unique_candidate_item_ids"],
                          census["matched_numeric_occurrences"], census["unmatched_numeric_occurrences"]),
                         (1040, 369, 1040, 0))
        self.assertEqual((census["empty_tokens"], census["nonnumeric_tokens"]), (1, 0))
        self.assertEqual(census["by_type"]["ACCEPT"]["numeric_occurrences"], 1000)
        self.assertEqual(census["by_type"]["MESSAGE"]["numeric_occurrences"], 40)
        malformed = receipt["malformed_or_incomplete_source_token"]
        self.assertEqual((malformed["script"], malformed["ordinal"], malformed["empty_candidate_token_count"]),
                         ("npc/quiz/equiz_03", 0, 1))
        relation = receipt["relation_to_service_stops"]
        self.assertEqual(relation["observed_random_item_service_stop_groups"], 76)
        self.assertFalse(relation["exact_76_group_to_55_section_join_verified"])
        joined = self.report["getranditem_source_join"]
        self.assertEqual(joined["source_sections"], 39)
        self.assertEqual(joined["unrepresented_accept_sections"], 12)
        self.assertFalse(relation["service_return_observed"])
        self.assertFalse(relation["random_candidate_selected"])
        self.assertFalse(relation["item_created"])
        self.assertFalse(relation["player_inventory_write_observed"])
        limits = receipt["limits"]
        self.assertTrue(limits["itemset_source_membership_verified"])
        self.assertFalse(limits["final_random_choice_verified"])
        self.assertTrue(limits["later_public_source_randitem_semantics_not_same_build_proof"])
        self.assertFalse(limits["official_early_deployment_proven"])


    def test_operand_reader_supports_ordered_commands_and_extra_controls(self):
        self.assertEqual(crosswalk._action_operands("09", {
            "commands": [{"name": "DelItem", "item_id": 2603, "explicit_quantity": None}],
            "extra_controls": [{"name": "GetRandItem", "values_in_source_order": [450, 451, 449]}],
        }, "GetRandItem"), ["450,451,449"])
        self.assertEqual(crosswalk._action_operands("10", {
            "commands": [{"name": "GetItem", "item_id": 2392, "explicit_quantity": 1}],
        }, "GetItem"), ["2392*1"])
        self.assertEqual(crosswalk._action_operands("12", {
            "commands": [{"key": "GetItem", "raw_operand": "2527", "operands": [{"item_id": 2527}]}],
        }, "GetItem"), ["2527"])
        self.assertEqual(crosswalk._action_operands("16", {
            "controls": {"GetPet": ["14"], "DelPet": ["1,2"]},
        }, "DelPet"), ["1,2"])

if __name__ == "__main__":
    unittest.main()
