import unittest
from tools.stoneage_character_npc_unified_reference import COUNTS,coverage,enemy_tag

class UnifiedReferenceTests(unittest.TestCase):
    def test_disjoint_complete_partition(self):
        admitted=set(range(1742));texts=set(range(511))|{1800,1801}
        groups={};start=511
        for name,n in COUNTS.items():
            groups[name]=set(range(start,start+n));start+=n
        self.assertEqual(coverage(admitted,texts,groups,full=True),
            dict(admitted=1742,text=511,functions=1170,interactive=1681,visual_only=61))
        groups["enemies"]=set()
        self.assertEqual(coverage(admitted,texts,groups,full=False)["interactive"],1433)
        groups["warps"].remove(next(iter(groups["warps"])))
        groups["warps"].add(0)
        with self.assertRaises(ValueError):coverage(admitted,texts,groups,full=False)
        self.assertNotEqual(enemy_tag(("a",1)),enemy_tag(("a",2)))
if __name__=="__main__":unittest.main()
