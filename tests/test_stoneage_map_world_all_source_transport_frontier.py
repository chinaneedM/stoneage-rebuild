from unittest import TestCase
from tools.stoneage_map_world_all_source_transport_frontier import literal_targets,scope

class AllSourceFrontierTests(TestCase):
    def test_strict_literal_fields_and_all_branches(self):
        data=b"FREE:ITEM=1|WARP:10301,4,5|WARP:10302,2,1|NPCPOINT:10303,2,1|WARP:10304,2,1junk"
        self.assertEqual(literal_targets(b"warpman",data),[("warp",(10301,4,5)),("warp",(10302,2,1))])
        self.assertEqual(literal_targets(b"bus",b"routeto1:10301,4,5"),[])
        self.assertEqual(literal_targets(b"airplane",b"routeto1:10301,4,5,0;10302,1,1,0"),
                         [("routeto1",(10301,4,5)),("routeto1",(10302,1,1))])

    def test_unmaterialized_and_expansion_separate(self):
        self.assertEqual(scope(9,2,{1,2},{1}),"SOURCE_LAYOUT_UNAVAILABLE")
        self.assertEqual(scope(1,9,{1,2},{1}),"TARGET_LAYOUT_UNAVAILABLE")
        self.assertEqual(scope(1,2,{1,2},{1}),"BASE_TO_EXPANSION")
