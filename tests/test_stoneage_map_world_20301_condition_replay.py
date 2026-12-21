import unittest
from tools.stoneage_map_world_20301_condition_replay import predicate

class CaveConditionTests(unittest.TestCase):
    def test_exact_or_and_truth_table(self):
        for level in (0,1,80):
            for ended in ((),(4,),(40,),(4,40)):
                for active in ((),(4,),(40,),(4,40)):
                    self.assertEqual(predicate(level,frozenset(ended),frozenset(active)),
                        level>0 and 4 in ended and (40 in ended or 40 in active))
