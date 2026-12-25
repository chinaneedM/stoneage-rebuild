import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tools.stoneage_quest_courier_reference import contract,match_visuals,eligible,tag,reference_text

ROOT=Path(__file__).resolve().parents[1]
INDEX=ROOT/"research/recovered"/"STONEAGE-QUEST-STORY-ENTRY-COURIER-BINDINGS-20261225.json"

class CourierReference(unittest.TestCase):
    def test_exact_accepted_source_coordinates_and_overlap(self):
        ready,held=contract(INDEX)
        self.assertEqual({r["floor"] for r in ready.values()},{1011,2011,3011,4011})
        self.assertEqual(set(held.values()),{1014,2014,3014,4014})
        self.assertEqual(len({tag(k) for k in ready}),4)
        self.assertEqual(match_visuals(list(ready.values()),ready),ready)
        with self.assertRaises(ValueError):match_visuals(list(ready.values())[:-1],ready)
        rows=list(ready.values());rows[0]=dict(rows[0],x=rows[0]["x"]+1)
        with self.assertRaises(ValueError):match_visuals(rows,ready)
        with self.assertRaises(ValueError):match_visuals(list(ready.values())+[next(iter(ready.values()))],ready)
    def test_interaction_visibility_and_read_only_text(self):
        ready,held=contract(INDEX);key,row=next(iter(ready.items()))
        pack=SimpleNamespace(quest_references=ready,source_present=lambda k:True)
        p=SimpleNamespace(floor_id=row["floor"],x=row["x"]+1,y=row["y"])
        self.assertIs(eligible(pack,key,p,{key}),row)
        self.assertIsNone(eligible(pack,key,p,set()))
        self.assertIsNone(eligible(pack,next(iter(held)),p,{key}))
        self.assertIsNone(eligible(pack,key,SimpleNamespace(floor_id=p.floor_id,x=p.x+10,y=p.y),{key}))
        pack.source_present=lambda k:False
        self.assertIsNone(eligible(pack,key,p,{key}))
        text=reference_text(row)
        self.assertIn("不能接取或交付",text);self.assertIn("未改变",text)
        self.assertEqual(len(row["stages"]),3)

if __name__=="__main__":
    unittest.main()
