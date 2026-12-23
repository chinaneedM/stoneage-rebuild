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

    def test_exact_shifted_archive(self):
        from tools.stoneage_character_npc_exchange_reference import corrected_additional_create,PORU_CORRECTIONS,PORU_CREATE_SHA
        for ordinal,block,floor,graphic,born,arg,sha in PORU_CORRECTIONS:
            key=("poru/poru02.create",ordinal)
            src=[None]*16;src[4]=block;src[5]=floor;src[6]=graphic;src[8]=born
            a=dict(create_source_sha=PORU_CREATE_SHA,floorid=floor,graphic_alias_numeric=graphic,
                   borncenter_numeric=born,original_script_path=arg,original_script_sha=sha)
            rows={(key[0],ordinal+1):a}
            self.assertEqual(corrected_additional_create(rows,key,src,PORU_CREATE_SHA,arg,sha),(a,True))
            with self.assertRaises(ValueError):corrected_additional_create(rows,key,src,PORU_CREATE_SHA,arg,"bad")
