import unittest
from tools.stoneage_character_npc_generation_functions import expected_counts,functions_for
class GenerationFunctionTests(unittest.TestCase):
    def test_counts_and_exact_source(self):
        self.assertEqual(sum(expected_counts(False,True).values()),43)
        self.assertEqual(sum(expected_counts(True,True).values()),70)
        self.assertEqual(sum(expected_counts(True,False).values()),43)
        key=("a",0);row=dict(key=list(key),role="ExChangeMan",floor=1,block_sha256="x",argument_ref="a.arg",argument_sha256="y")
        s=[None]*16;s[4]="x";s[5]=1;s[6]=7;s[13]=[["a.template",0]];s[15]=[["a.arg","EXACT_SAME_NPC_SUBTREE_PATH","y"]]
        v=dict(role="ExChangeMan",floor=1,graphic=7)
        self.assertEqual(functions_for([row],{key:s},{key:v},"ExChangeMan")[0][-2:],["a.template",0])
        with self.assertRaises(ValueError):functions_for([dict(row,argument_sha256="bad")],{key:s},{key:v},"ExChangeMan")
