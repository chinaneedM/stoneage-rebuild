from unittest import TestCase
from tools.stoneage_map_world_mixed_101_visual import choose_later

class MixedVisualTests(TestCase):
    def test_only_absent_early_aliases_use_later(self):
        early=[dict(alias=1,status="strict"),dict(alias=2,status="ABSENT"),dict(alias=3,status="DUPLICATE")]
        later=[dict(alias=k,unique_strict_later_pixel_candidate=True,candidates=[dict(alias=k)]) for k in (1,2,3)]
        self.assertEqual(choose_later({1,2,3},early,later),{2:{"alias":2}})
