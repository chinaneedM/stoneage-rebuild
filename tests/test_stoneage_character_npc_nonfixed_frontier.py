import unittest
from tools.stoneage_character_npc_nonfixed_frontier import lane
class NonfixedFrontierTests(unittest.TestCase):
    def test_priority_and_boundaries(self):
        self.assertEqual(lane("classic_warp",{"RANDOM_BIRTH_REGION"}),"MAP_TRIGGER_SEPARATE")
        self.assertEqual(lane("unresolved",{"NAME_MISSING"}),"TEMPLATE_ROLE_EVIDENCE")
        self.assertEqual(lane("other_function",{"BIRTH_MISSING","RANDOM_BIRTH_REGION"}),"PLACEMENT_EVIDENCE")
        self.assertEqual(lane("npc_enemy",{"RANDOM_BIRTH_REGION","DIRECTION_UNRESOLVED"}),"GENERATION_LIFECYCLE_EVIDENCE")
        self.assertEqual(lane("other_function",{"DIRECTION_UNRESOLVED"}),"PRESENTATION_SOURCE_EVIDENCE")
        with self.assertRaises(ValueError):lane("other_function",set())
