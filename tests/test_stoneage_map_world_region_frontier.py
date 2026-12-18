import unittest
import json
from tools.stoneage_map_world_region_frontier import census,read_pinned,GEOMETRY,COVERAGE


class RegionFrontierTest(unittest.TestCase):
    def test_exact_source_census(self):
        r=census(read_pinned(GEOMETRY),json.loads(read_pinned(COVERAGE)))
        self.assertEqual((r["canonical_count"],r["baseline_graph_count"],r["baseline_complement_count"]),(826,223,603))
        self.assertEqual(r["weak_group_count"],280)
        self.assertEqual(len(r["weak_groups"][0]),208)
        self.assertEqual(sum(map(len,r["weak_groups"])),603)
        self.assertEqual({x["seed"]:(x["raw_full_count"],x["raw_induced_count"]) for x in r["seeds"]},
                         {6000:(6,6),5100:(79,79),500:(13,13),5000:(79,79),300:(79,79),
                          21301:(42,31),21001:(27,16),21201:(26,15),11201:(25,14)})
        self.assertEqual(r["newly_verified_floor_ids"],[])

    def test_weak_connectivity_not_direction_or_timed_activation(self):
        g="MATERIALIZABLE_WARP|source=2,0,0|placement=1|destination=1,0,0|conditional_time=0\nMATERIALIZABLE_WARP|source=1,0,0|placement=2|destination=3,0,0|conditional_time=1"
        r=census(g,{"graph":{"reachable_floor_ids":[3],"unreachable_floor_ids":[1,2]}},seeds=(1,2))
        self.assertEqual(r["weak_groups"],[[1,2]])
        self.assertEqual([x["raw_induced_count"] for x in r["seeds"]],[1,2])


if __name__=="__main__":unittest.main()
