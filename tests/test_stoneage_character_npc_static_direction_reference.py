import unittest
from tools.stoneage_character_npc_static_direction_reference import static_rows,KEYS,FIFTH_KEY

class StaticReferenceTests(unittest.TestCase):
    def test_five_position_qualified_keys_preserve_raw_direction(self):
        rows=[dict(key=list(k),static_index=i,status="DIRECTION_INDEPENDENT_STATIC",raw_direction=None) for k,i in zip(KEYS,[4766,4766,4767,4766])]
        rows.append(dict(key=list(FIFTH_KEY),floor=21009,graphic=10063,static_index=4767,raw_direction=46,accepted_parser_value=46,status="DIRECTION_INDEPENDENT_STATIC"))
        report=dict(strict_invariant_rows=5,strict_invariant_out_of_range=1,probed_pairs=32,rows=rows)
        self.assertEqual(len(static_rows(report)),5)
        self.assertEqual(static_rows(report)[-1]["raw_direction"],46)
        rows[-1]["raw_direction"]=6
        with self.assertRaises(ValueError):static_rows(report)
        rows[-1]["raw_direction"]=46;rows[0]["static_index"]=0
        with self.assertRaises(ValueError):static_rows(report)
