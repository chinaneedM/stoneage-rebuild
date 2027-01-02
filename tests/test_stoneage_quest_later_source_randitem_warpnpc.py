import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "research/recovered/STONEAGE-QUEST-LATER-SOURCE-RANDITEM-WARPNPC-SEMANTICS-20270101.json"


class LaterSourceRandItemWarpNpcSemantics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(RECEIPT.read_text(encoding="utf-8"))

    def test_source_identity_is_pinned_as_later_comparison_only(self):
        source = self.doc["comparison_source"]
        self.assertEqual(source["repository"], "gavinlinasd/StoneAge")
        self.assertEqual(source["commit"], "1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56")
        self.assertEqual(source["file"], "gmsv/src/npc/npc_exchangeman.c")
        self.assertIn("not proven identical", source["source_scope"])

    def test_randitem_uses_one_based_modulo_selection_and_inventory_cleanup(self):
        fn = self.doc["functions"]["NPC_RandItemGet"]
        self.assertEqual(fn["lines"], [2890, 2949])
        self.assertIn("rand() % rand_j", fn["control_flow"][1])
        self.assertIn("replace it with rand_j", fn["control_flow"][1])
        self.assertIn("destroy the created item", fn["control_flow"][5])
        self.assertIn("1..N", fn["selection_semantics"])
        self.assertFalse(self.doc["limits"]["original_mixed25_RandItemGet_body_static_verified"])
        self.assertFalse(self.doc["limits"]["actual_player_item_write_observed"])

    def test_warpnpc_moves_meindex_and_rotates_candidate_points(self):
        fn = self.doc["functions"]["NPC_EventWarpNpc"]
        self.assertEqual(fn["lines"], [228, 279])
        self.assertIn("CHAR_warpToSpecificPoint(meindex,floor,x,y)", fn["control_flow"][5])
        self.assertIn("NPC/entity", fn["target_identity"])
        self.assertIn("sequential candidate rotation", fn["selection_semantics"])
        self.assertFalse(self.doc["limits"]["original_mixed25_EventWarpNpc_body_static_verified"])
        self.assertFalse(self.doc["limits"]["actual_NPC_position_change_observed"])

    def test_randitem_candidates_join_selected_original_itemset_without_claiming_award(self):
        from tools import stoneage_quest_exchange_audit as audit
        path = ROOT / "research/recovered/STONEAGE-QUEST-GETRANDITEM-ITEMSET-JOIN-20270101.json"
        raw = path.read_bytes()
        self.assertEqual(audit.git_blob(raw), "ddeefea0a7e55c3457bda84edd66b9ec44697de6")
        receipt = json.loads(raw)
        self.assertEqual(receipt["source"]["selected_item_table"]["sha256"],
                         "a415e78f9aab2e5ea5ca92ecb7430253f7be1ba7c876d6b0bb6d067b1b466688")
        self.assertEqual(receipt["source"]["setup_selection"]["itemset3file"], "data/itemset.txt")
        self.assertTrue(receipt["source"]["private_catalogue"]["all_crc_verified_this_turn"])
        self.assertFalse(receipt["source"]["raw_itemset_member_reextracted_this_turn"])
        self.assertEqual(receipt["source"]["private_catalogue"]["embedded_catalogue_sha256"],
                         "0438c4fc9bf945223d46c24e9d374de436f2ac981c23fa282776281c2e772e60")
        census = receipt["census"]
        self.assertEqual(census["source_sections"], 55)
        self.assertEqual(census["types"], {"ACCEPT": 51, "MESSAGE": 4})
        self.assertEqual(census["numeric_candidate_occurrences"], 1040)
        self.assertEqual(census["unique_candidate_item_ids"], 369)
        self.assertEqual(census["matched_numeric_occurrences"], 1040)
        self.assertEqual(census["unmatched_numeric_occurrences"], 0)
        self.assertEqual(census["empty_tokens"], 1)
        source_sections = receipt["source_sections"]
        self.assertEqual(len(source_sections), 55)
        self.assertEqual(sum(x[2] == "ACCEPT" for x in source_sections), 51)
        self.assertEqual(sum(x[2] == "MESSAGE" for x in source_sections), 4)
        self.assertEqual(len({(x[0], x[1]) for x in source_sections}), 55)
        self.assertEqual(sum(x[6] for x in source_sections), 1053)\n        self.assertEqual(census["numeric_candidate_occurrences"], 1040)\n        self.assertEqual(sum(x[6] for x in source_sections) - census["numeric_candidate_occurrences"], 13)
        self.assertEqual(sum(x[7] for x in source_sections), 1)
        import hashlib
        self.assertEqual(hashlib.sha256(json.dumps(source_sections, ensure_ascii=False,
                         sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                         census["source_sections_sha256"])
        self.assertEqual(receipt["malformed_or_incomplete_source_token"]["script"],
                         "quiz/equiz_03")
        self.assertFalse(receipt["relation_to_service_stops"]["random_candidate_selected"])
        self.assertFalse(receipt["relation_to_service_stops"]["item_created"])
        self.assertFalse(receipt["relation_to_service_stops"]["player_inventory_write_observed"])

    def test_pet_random_branch_is_not_generalized_to_randitem(self):
        self.assertIn("Do not generalize", self.doc["crosswalk_implications"]["GetPet_comma_branch"])
        self.assertIn("NPC-position", self.doc["crosswalk_implications"]["NpcWarp"])


if __name__ == "__main__":
    unittest.main()
