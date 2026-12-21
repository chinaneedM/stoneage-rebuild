import unittest
from tools.stoneage_map_world_region300_held_reference import eligible

class RegionalGateControls(unittest.TestCase):
    def test_conditions(self):
        for level in (0,64,65,79,80):
            for ended in (frozenset(),frozenset({4}),frozenset({28}),frozenset({28,31})):
                for active in (frozenset(),frozenset({31})):
                    self.assertEqual(eligible((300,118,171),level,ended,active),level>79 and 4 in ended)
                    for p in ((300,182,162),(300,247,222)):
                        self.assertEqual(eligible(p,level,ended,active),level>64 and 4 in ended)
                    self.assertEqual(eligible((31705,25,8),level,ended,active),
                        28 in ended and (31 in ended or 31 in active))
