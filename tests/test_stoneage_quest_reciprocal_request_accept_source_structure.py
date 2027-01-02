import unittest

from tools import stoneage_quest_reciprocal_request_accept_source_structure as audit
from tools.stoneage_quest_request_probe import digest

class ReciprocalRequestAcceptSourceStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()

    def test_quest26_has_two_opposite_item_reference_directions(self):
        row = self.doc["quest26_structure"]
        self.assertEqual(row["a_request_to_b_accept_item"], 2414)
        self.assertTrue(row["b_accept_deletes_same_item"])
        self.assertEqual(row["b_request_to_a_accept_item"], 2415)
        self.assertTrue(row["a_accept_deletes_same_item"])
        self.assertEqual(row["a_accept_getitem"], ["2414"])
        self.assertEqual(row["b_accept_getitem"], ["2415"])
        self.assertEqual(row["a_request_sp"], "LV>0&SP=1,LV>0&SP=2")
        self.assertEqual(row["b_request_sp"], "LV>0&SP=0,LV>0&SP=3")
        self.assertEqual(
            self.doc["quest26"]["side_a_clean"]["condition"],
            "ENDEV=2&ITEM!=2414&SP=0,ENDEV=2&ITEM!=2414&SP=3",
        )
        self.assertEqual(
            self.doc["quest26"]["side_b_clean"]["condition"],
            "ENDEV=2&ITEM!=2415&SP=1,ENDEV=2&ITEM!=2415&SP=2",
        )
        self.assertEqual(
            self.doc["quest26"]["side_a_accept"]["condition"], "NOWEV=2&ITEM=2415"
        )
        self.assertEqual(
            self.doc["quest26"]["side_b_accept"]["condition"], "NOWEV=2&ITEM=2414"
        )
        self.assertEqual(row["a_accept_endsetflg"], ["2"])
        self.assertEqual(row["b_accept_endsetflg"], ["2"])
        self.assertFalse(row["runtime_exchange_observed"])

    def test_quest13_has_two_item_matched_request_accept_stages(self):
        row = self.doc["quest13_structure"]
        self.assertEqual((row["event7_request_grant"], row["event7_accept_debit"]), (2425, 2425))
        self.assertEqual(row["event7_accept_additional_debit"], 2424)
        self.assertEqual((row["event8_request_grant"], row["event8_accept_debit"]), (2426, 2426))
        self.assertEqual(row["event8_accept_grant"], [{"item_id": 1206, "explicit_quantity": None}])
        self.assertIn("ENDEV=7", row["event8_request_condition"])
        self.assertEqual(row["event7_accept_endsetflg"], [7])
        self.assertEqual(row["event8_request_endev_read"], "ENDEV=7")
        self.assertEqual(row["event8_accept_endsetflg"], [8])
        self.assertTrue(row["same_numeric_event7_write_event8_read"])
        self.assertFalse(row["endsetflg_endev_runtime_semantic_equivalence_verified"])
        self.assertFalse(row["runtime_sequence_observed"])

    def test_SP_groups_crosswalk_to_fixed_descendant_savepoint_bit_semantics_only(self):
        row = self.doc["sp_bit_crosswalk"]
        fixed = row["fixed_descendant_semantics"]
        self.assertEqual(fixed["SP_equal"], "save-point bit N is present")
        self.assertEqual(fixed["SP_not_equal"], "save-point bit N is absent")
        self.assertEqual(
            row["quest26_source_bit_groups"],
            {
                "event02_1_request_SP": [1, 2],
                "event02_2_request_SP": [0, 3],
                "event02_1_clean_SP": [0, 3],
                "event02_2_clean_SP": [1, 2],
                "request_groups_partition_low_four_bits": True,
                "clean_groups_are_opposite_request_groups": True,
            },
        )
        self.assertEqual(
            row["controlled_fixture_rows"],
            [
                {
                    "birth": 1, "controlled_fixture_field30": 1,
                    "source_condition_SP_index": 0, "corresponding_bit_mask": 1,
                    "bit_present_in_controlled_fixture": True,
                    "origin_station": 22, "target_station": 21,
                    "issued_item": 2415, "returned_item": 2414,
                },
                {
                    "birth": 2, "controlled_fixture_field30": 2,
                    "source_condition_SP_index": 1, "corresponding_bit_mask": 2,
                    "bit_present_in_controlled_fixture": True,
                    "origin_station": 21, "target_station": 22,
                    "issued_item": 2414, "returned_item": 2415,
                },
            ],
        )
        parser = row["pinned_preserved_gmsv_condition_probe"]
        self.assertEqual(parser["native_function"], "NPC_ExChangeManEventCheck")
        self.assertEqual(parser["archive_sha256"],
                         "d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5")
        self.assertEqual(parser["field30_masks_tested"], list(range(16)))
        expected_matrix = []
        for mask in range(16):
            side_results = []
            for indices in ([1, 2], [0, 3]):
                group = next(
                    (i for i, bit in enumerate(indices, 1) if mask & (1 << bit)),
                    None,
                )
                side_results.append(
                    [[2, group], [0, 12, 234], "return", True]
                    if group is not None else [[-1, -1], None, "_rand", True]
                )
            expected_matrix.append(
                {"field30_mask": mask, "side_a": side_results[0], "side_b": side_results[1]}
            )
        self.assertEqual(parser["matrix_rows"], expected_matrix)
        carrier = row["pinned_preserved_gmsv_field30_bitcheck"]
        self.assertEqual(
            carrier["carrier_sha256"],
            "d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00",
        )
        self.assertEqual(carrier["carrier_bytes"], 1897867)
        self.assertEqual(carrier["native_function"], "_NPC_SavePointCheck")
        self.assertEqual(
            carrier["isolated_draft_rows"],
            [
                {"birth": 1, "field30": 1, "_NPC_SavePointCheck_indices": [0],
                 "_NPC_SavePointCheck_bits": [1, 0, 0, 0]},
                {"birth": 2, "field30": 2, "_NPC_SavePointCheck_indices": [1],
                 "_NPC_SavePointCheck_bits": [0, 1, 0, 0]},
                {"birth": 3, "field30": 4, "_NPC_SavePointCheck_indices": [2],
                 "_NPC_SavePointCheck_bits": [0, 0, 1, 0]},
                {"birth": 4, "field30": 8, "_NPC_SavePointCheck_indices": [3],
                 "_NPC_SavePointCheck_bits": [0, 0, 0, 1]},
            ],
        )
        self.assertIn("ISOLATED_UNICORN", carrier["execution_scope"])
        self.assertFalse(row["limits"]["pinned_GMSV_live_server_started"])
        self.assertEqual(
            row["controlled_fixture_source_pins"]["tool_git_blob"],
            "c5fa8c8f4ed365b0f817653f9b51a12a553ca8a4",
        )
        self.assertEqual(
            row["controlled_fixture_source_pins"]["test_git_blob"],
            "e796250420851a05c0ce549c4748f5445cab45cd",
        )
        for value in row["limits"].values():
            self.assertFalse(value)

    def test_flag_mutation_crosswalk_keeps_fixed_descendant_semantics_versioned(self):
        row = self.doc["flag_mutation_crosswalk"]
        fixed = row["fixed_descendant_semantics"]
        self.assertEqual(
            fixed["EndSetFlg"],
            "toggle NOWEVENT at EventNo when EventNo != -1, then set each ENDEVENT bit",
        )
        self.assertEqual(
            fixed["CleanFlg"],
            "conditionally clear each requested bit from both NOWEVENT and ENDEVENT",
        )
        observed = row["source_observations"]
        self.assertEqual(observed["quest26_accept_conditions"],
                         ["NOWEV=2&ITEM=2415", "NOWEV=2&ITEM=2414"])
        self.assertEqual(observed["quest26_accept_EndSetFlg"], [["2"], ["2"]])
        self.assertEqual(observed["quest26_clean_CleanFlg"], [["2"], ["2"]])
        self.assertEqual(observed["quest13_event7_EndSetFlg"], [7])
        self.assertIn("ENDEV=7", observed["quest13_event8_request_condition"])
        self.assertEqual(observed["quest13_event8_EndSetFlg"], [8])
        transitions = row["fixed_descendant_synthetic_transitions"]
        self.assertEqual(transitions["quest26_EndSetFlg2"]["after_now"], [])
        self.assertEqual(transitions["quest26_EndSetFlg2"]["after_end"], [2])
        self.assertEqual(transitions["quest26_CleanFlg2"]["after_now"], [])
        self.assertEqual(transitions["quest26_CleanFlg2"]["after_end"], [])
        self.assertEqual(transitions["quest13_EndSetFlg7"]["after_end"], [7])
        self.assertEqual(transitions["quest13_EndSetFlg8"]["after_end"], [8])
        for value in row["limits"].values():
            self.assertFalse(value)

    def test_same_GMSV_flag_helper_call_boundaries_are_not_mistaken_for_mutations(self):
        row = self.doc["flag_mutation_crosswalk"]["same_GMSV_call_boundary"]
        self.assertEqual(
            row["branch_accept_routes"],
            [
                {
                    "field30": 1, "issued_item": 2415, "accepted_item": 2414,
                    "accept_callback_sequence": [
                        ["remove"], ["create"], ["insert"], ["clear", 2], ["finish", 2]
                    ],
                    "nowevent_toggle_helper": "_NPC_NowEventSetFlgCls",
                    "endevent_set_helper": "_NPC_EventSetFlg",
                    "raw_callback_clear_label_is_semantic_clear": False,
                    "helper_bodies_executed": False,
                },
                {
                    "field30": 2, "issued_item": 2414, "accepted_item": 2415,
                    "accept_callback_sequence": [
                        ["remove"], ["create"], ["insert"], ["clear", 2], ["finish", 2]
                    ],
                    "nowevent_toggle_helper": "_NPC_NowEventSetFlgCls",
                    "endevent_set_helper": "_NPC_EventSetFlg",
                    "raw_callback_clear_label_is_semantic_clear": False,
                    "helper_bodies_executed": False,
                },
            ],
        )
        self.assertEqual(
            row["clean_helper_entry_stops"],
            [
                {"script": "sainasu/event/event02_1", "ordinal": 0, "field30": 1,
                 "stop": "_NPC_NowEndEventSetFlgCls", "operand": 2,
                 "pre_stop_changes": [], "callee_body_executed": False},
                {"script": "sainasu/event/event02_2", "ordinal": 0, "field30": 2,
                 "stop": "_NPC_NowEndEventSetFlgCls", "operand": 2,
                 "pre_stop_changes": [], "callee_body_executed": False},
            ],
        )
        self.assertEqual(
            row["carrier_exe_sha256"],
            self.doc["sp_bit_crosswalk"]["pinned_preserved_gmsv_field30_bitcheck"]["carrier_sha256"],
        )
        interpretation = row["interpretation"]
        self.assertEqual(interpretation["nowevent_toggle_semantics"],
                         "FIXED_DESCENDANT_SOURCE_COMPARISON_ONLY")
        self.assertEqual(interpretation["endevent_set_semantics"],
                         "FIXED_DESCENDANT_SOURCE_COMPARISON_ONLY")
        self.assertEqual(interpretation["clean_helper_semantics"],
                         "FIXED_DESCENDANT_SOURCE_COMPARISON_ONLY")
        self.assertIn("instrumentation label only", interpretation["raw_callback_clear_label"])
        for value in row["limits"].values():
            self.assertFalse(value)

    def test_current_continuity_entries_link_the_same_GMSV_evidence_and_limits(self):
        root = audit.ROOT.parent.parent
        doc = (root / "docs/continuity/STONEAGE-QUEST26-SP-BIT-SEMANTICS-CROSSWALK-20270102.md").read_text("utf8")
        chain = (root / "docs/continuity/STONEAGE-QUEST-CHAIN-CONTINUITY-20270101.md").read_text("utf8")
        protocol = (root / "docs/PROJECT-CONTINUITY-PROTOCOL-R2.md").read_text("utf8")
        self.assertIn("d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00", doc)
        self.assertIn("NPC_ExChangeManEventCheck", doc)
        self.assertIn("官方部署", doc)
        self.assertIn("STONEAGE-QUEST26-SP-BIT-SEMANTICS-CROSSWALK-20270102.md", chain)
        self.assertIn("NPC_ExChangeManEventCheck", chain)
        self.assertIn("STONEAGE-QUEST26-SP-BIT-SEMANTICS-CROSSWALK-20270102.md", protocol)
        self.assertIn("官方部署身份", protocol)

    def test_all_events_retain_exact_file_and_section_sha(self):
        for family in ("quest13", "quest26"):
            for row in self.doc[family].values():
                self.assertRegex(row["file_sha256"], r"^[0-9a-f]{64}$")
                self.assertRegex(row["section_sha256"], r"^[0-9a-f]{64}$")
                self.assertIsInstance(row["condition"], str)

    def test_static_structure_does_not_promote_execution_or_completion(self):
        for key, value in self.doc["limits"].items():
            if key != "official_deployment_authenticated":
                self.assertFalse(value)
        self.assertFalse(self.doc["limits"]["official_deployment_authenticated"])

    def test_document_digest(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))

if __name__ == "__main__":
    unittest.main()