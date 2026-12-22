import unittest
from tools.stoneage_character_npc_enemy_reference import verify_roster,unique_row,enemy_text

class EnemyReferenceTests(unittest.TestCase):
    def test_paired_tables_are_distinct(self):
        a={5:[dict(TEMPNO=8,LV_MIN=3,LV_MAX=7,CREATE_MIN=1,CREATE_MAX=3)]}
        b={5:[dict(TEMPNO=8,LV_MIN=2,LV_MAX=9,CREATE_MIN=2,CREATE_MAX=4)]}
        bases={8:[(dict(IMGNUMBER=21,PETFLG=1),"fixture")]}
        row=verify_roster([5,8,21,1],[("a","b",a,bases),("c","d",b,bases)])
        self.assertEqual([x["raw_levels"] for x in row["pairs"]],[(3,7),(2,9)])
        with self.assertRaises(ValueError):verify_roster([5,8,22,1],[("a","b",a,bases)])
        with self.assertRaises(ValueError):unique_row({5:[1,2]},5)
    def test_no_unknown_formation(self):
        self.assertIn("不推测阵容",enemy_text(dict(indexed=False)))
        self.assertIn("不选择出战敌人",enemy_text(dict(indexed=False)))
if __name__=="__main__":unittest.main()
