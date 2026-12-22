import unittest
from tools.stoneage_character_npc_animation import frame_index

class AnimationTests(unittest.TestCase):
    def test_preview_order_boundaries_and_loop(self):
        self.assertEqual([frame_index(1000,8,t) for t in (0,124,125,999,1000,1125)],[0,0,1,7,0,1])
        for duration,count in ((750,13),(800,27),(1500,46)):
            self.assertEqual([frame_index(duration,count,(i*duration+count-1)//count) for i in range(count)],list(range(count)))
        for args in ((0,8,0),(1000,0,0),(1000,8,-1),(1000,8,1.0)):
            with self.assertRaises(ValueError):frame_index(*args)
if __name__=="__main__":unittest.main()
