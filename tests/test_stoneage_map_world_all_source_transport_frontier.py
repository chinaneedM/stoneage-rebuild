from unittest import TestCase
from tools.stoneage_map_world_all_source_transport_frontier import literal_targets,scope,classify_empty_reference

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

    def test_zero_target_not_entry(self):
        row=dict(source_warp_coordinate_triples=[[0,0,0]],source_condition_keywords={"ITEM":1},
                 source_NPCPOINT_coordinate_triples=[[10301,2,3]],source_unparsed_numeric_fields=[])
        self.assertEqual(classify_empty_reference([row])["category"],"ZERO_TARGET_ONLY")
        self.assertEqual(classify_empty_reference([row])["npcpoint_triples"],1)
        row["source_warp_coordinate_triples"]=[]
        self.assertEqual(classify_empty_reference([row])["category"],"NO_WARP_TRIPLE")
        row["source_warp_coordinate_triples"]=[[10301,2,3]]
        with self.assertRaises(ValueError):
            classify_empty_reference([row])
