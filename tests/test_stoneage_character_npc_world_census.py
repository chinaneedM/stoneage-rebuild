import unittest
from tools.stoneage_character_npc_world_census import join,run

def source(n,f,graphic):
    return ["a.create",n,0,1,"hash",f,graphic,[1,1,1,1],None,1,0,"template","exact",[],None,[]]

class CensusTests(unittest.TestCase):
    def test_join_scope_roles_and_no_instance_claim(self):
        rows=[source(0,1,0),source(1,2,16122),source(2,147,1),source(3,99,None)]
        graphics=[["a.create",0,"Warp",0,[]],["a.create",1,"TownPeople",16122,[0]],
                  ["a.create",2,"NPCEnemy",1,[]],["a.create",3,"",None,[]]]
        r=join(rows,graphics,{1},{2,3})
        self.assertEqual(r["scope_counts"],{"base":1,"expanded":1,"held147":1,"outside":1})
        self.assertEqual(r["no_source_block_floors"],[3])
        self.assertEqual(r["groups"]["other_function"]["same_carrier_spr_index"],1)
        self.assertFalse(r["actual_runtime_instances_verified"])
        self.assertFalse(r["quest_unlocked"])
        for bad in (graphics[:-1],graphics+[graphics[0]],
                    [graphics[0],["a.create",1,"TownPeople",7,[]],*graphics[2:]]):
            with self.assertRaises(ValueError):join(rows,bad,{1},{2,3})
        with self.assertRaises(ValueError):join(rows,graphics,{1,147},{2,3})

    def test_full_retained_source_census(self):
        r=run()
        self.assertEqual(r["source_block_count"],4985)
        self.assertEqual(len(r["no_source_block_floors"]),434)
        self.assertEqual(r["groups"]["classic_warp"]["positive_graphic"],1)
        self.assertEqual(r["groups"]["other_function"]["same_carrier_spr_index"],291)
        self.assertEqual(r["groups"]["npc_enemy"]["same_carrier_spr_index"],267)
        self.assertEqual(r["groups"]["unresolved"]["rows"],87)

if __name__=="__main__":unittest.main()
