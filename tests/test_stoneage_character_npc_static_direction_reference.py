import unittest
from tools.stoneage_character_npc_static_direction_reference import static_rows,KEYS

class StaticReferenceTests(unittest.TestCase):
    def test_only_four_position_qualified_keys(self):
        rows=[dict(key=list(k),static_index=i,status="DIRECTION_INDEPENDENT_STATIC",raw_direction=None) for k,i in zip(KEYS,[4766,4766,4767,4766])]
        rows.append(dict(key=["held",0],static_index=4767,raw_direction=46))
        report=dict(strict_invariant_rows=5,strict_invariant_out_of_range=1,probed_pairs=32,rows=rows)
        self.assertEqual(len(static_rows(report)),4)
        rows[0]["static_index"]=0
        with self.assertRaises(ValueError):static_rows(report)
