import unittest
from tools.stoneage_character_npc_raw_direction8_sprite import exact_action_summary

class RawDirection8Tests(unittest.TestCase):
    def test_literal_eight_not_zero(self):
        group=dict(animations=[dict(direction=0,anim_no=0,frames=[(10,0,0,0)],duration=1),
                               dict(direction=8,anim_no=3,frames=[(0xffffffff,0,0,0)],duration=2)])
        r=exact_action_summary(group)
        self.assertEqual(r["direction_action_counts"],[[0,0,1],[8,3,1]])
        self.assertEqual(r["raw8_actions"],[dict(action=3,frame_count=1,duration_raw=2,invalid_bitmap_tokens=1)])
