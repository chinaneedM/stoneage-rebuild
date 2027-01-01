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

    def test_pet_random_branch_is_not_generalized_to_randitem(self):
        self.assertIn("Do not generalize", self.doc["crosswalk_implications"]["GetPet_comma_branch"])
        self.assertIn("NPC-position", self.doc["crosswalk_implications"]["NpcWarp"])


if __name__ == "__main__":
    unittest.main()
