import unittest
from tools.stoneage_character_npc_template_seed_visual import candidate_status

class TemplateSeedVisualTests(unittest.TestCase):
    def test_exact_seed_only(self):
        row=dict(exact_seed_reuse_candidate=True,occupancy_status="EXISTING_OCCUPANT",occupant_count=1,
                 active_warp=False,other_source_keys=[],direct_callback_keys=[])
        self.assertEqual(candidate_status(row),"EXACT_SEED_VISUAL_CANDIDATE")
        self.assertEqual(candidate_status(dict(row,other_source_keys=[["a",1]])),"SOURCE_CELL_CONFLICT")
        self.assertEqual(candidate_status(dict(row,exact_seed_reuse_candidate=False)),"NO_EXACT_SEED")
