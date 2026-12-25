import unittest
from tools.stoneage_quest_courier_conditions import contract,literal_item_preview,parse_sections,prove_stage,MARKERS

class CourierConditions(unittest.TestCase):
    def test_four_source_contracts_and_boundaries(self):
        scripts=contract()
        self.assertEqual(len(scripts),4)
        self.assertEqual(sum(len(x["sections"]) for x in scripts.values()),28)
        self.assertEqual(sum(len(x["stages"]) for x in scripts.values()),12)
        for script in scripts.values():
            for stage in script["stages"][:2]:
                lo,hi=stage["source_level_literal_range"];item=stage["source_required_ITEM"]
                for level in range(lo,hi+1):
                    hit=literal_item_preview(script,level,0,{item})
                    self.assertEqual(hit["status"],"LITERAL_ITEM_MATCH_ONLY")
                    self.assertFalse(hit["execution_enabled"])
                    self.assertEqual(literal_item_preview(script,level,0,set())["status"],"ITEM_LITERAL_MISMATCH")
                    self.assertEqual(literal_item_preview(script,level,1,{item})["status"],"TRANS_LITERAL_MISMATCH")
            self.assertEqual(literal_item_preview(script,20,0,set())["status"],"HELD_PET_SEMANTICS")
            self.assertEqual(literal_item_preview(script,29,0,set())["status"],"HELD_PET_SEMANTICS")
            self.assertEqual(literal_item_preview(script,30,0,set())["status"],"HELD_LEVEL_30_GAP")
            self.assertEqual(literal_item_preview(script,31,0,set())["status"],"OUTSIDE_NEWCOMER_LITERAL")
    def test_strict_parser_and_reward_clauses(self):
        raw=("\n".join(m+"|FREE:LV>30|OVER" for m in MARKERS)).encode()
        self.assertEqual(len(parse_sections(raw)),7)
        with self.assertRaises(ValueError):parse_sections(raw.replace(b"OVER",b"",1))
        with self.assertRaises(ValueError):parse_sections(raw.replace(b"FREE:LV>30",b"FREE:LV>30|FREE:LV>30",1))
        stage=next(iter(contract().values()))["stages"][0]
        iid=stage["source_required_ITEM"]
        fields=dict(FREE=",".join(f"LV={n}&TRANS=0&ITEM={iid}" for n in range(1,10)),
                    AddGold=str(stage["AddGold_literal"]),AddExps=str(stage["AddExps_literal"]),DelItem=stage["source_DelItem_literal"])
        self.assertEqual(prove_stage(fields,stage),9)
        for bad in (dict(fields,FREE=fields["FREE"]+",LV=9&TRANS=0&ITEM="+str(iid)),dict(fields,FREE=fields["FREE"].replace("TRANS=0","TRANS=1",1)),dict(fields,AddGold="0"),dict(fields,DelPet="1")):
            with self.assertRaises(ValueError):prove_stage(bad,stage)

if __name__=="__main__":unittest.main()
