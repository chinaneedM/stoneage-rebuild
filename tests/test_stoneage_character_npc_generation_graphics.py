import unittest
from tools.stoneage_character_npc_generation_graphics import select_rows

class GenerationGraphicsTests(unittest.TestCase):
    def test_exact_partition_and_direction(self):
        rows=[];source={}
        for i in range(147):
            status="PAIR_REUSABLE_STRICT" if i<56 else "PAIR_NOT_PREVIOUSLY_QUALIFIED" if i<146 else "RAW_DIRECTION_HELD"
            r=dict(key=["a",i],block_sha256=str(i),floor=1,graphic=7,direction=0 if i<146 else 8,point=[2,3],role="TownPeople",graphic_status=status)
            rows.append(r);source["a",i]=dict(r,birth_rect=[2,3,2,3])
        self.assertEqual(len(select_rows(dict(source_rows=rows),source)),90)
        rows[56]["graphic"]=8
        with self.assertRaises(ValueError):select_rows(dict(source_rows=rows),source)
