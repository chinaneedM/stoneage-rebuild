import unittest
from tools.stoneage_character_npc_generation_loader_frontier import graphic_frontier
from tools.stoneage_character_npc_nonfixed_frontier import SPAWN_SHA

class GenerationLoaderFrontierTests(unittest.TestCase):
    def test_pair_identity_and_collision_are_separate(self):
        row=dict(key=["a",0],block_sha256="a",floor=1,birth_rect=[2,3,2,3],role="TownPeople",graphic=7,direction=0)
        spawn=dict(candidates=[dict(source_ref="old",ordinal=1,floor=1,birth_rect=[2,3,2,3])])
        g=dict(spawn_report_sha256=SPAWN_SHA,rows=[dict(graphic=n,direction=0,status="STATIC_STRICT",material={"index":n}) for n in range(321)])
        result=graphic_frontier([row,dict(row,key=["b",0],direction=8)],spawn,g)
        self.assertEqual(result[0]["graphic_status"],"PAIR_REUSABLE_STRICT")
        self.assertEqual(result[1]["graphic_status"],"RAW_DIRECTION_HELD")
        self.assertEqual(result[0]["existing_fixed_source_keys"],[["old",1]])
        self.assertEqual(result[0]["same_batch_cell_count"],2)
        self.assertFalse(result[0]["runtime_admitted"])
