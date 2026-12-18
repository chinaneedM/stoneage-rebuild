import unittest
from tools.stoneage_map_world_chatroom_native_screen import source_contract,compiled_screen

class NativeScreenTest(unittest.TestCase):
    def test_preserve_outbound_ticket_and_return_delete_scope(self):
        issue=b"EventNo:-1|TYPE:ACCEPT|EVENT:LV>0|GetItem:2521|DelItem:2522,2523,2524,2597,2598,2599,2600,2601,2602|EventEnd|EventNo:-1|TYPE:MESSAGE|EVENT:ITEM=2521|EventEnd"
        out=b"WARP:110,37,21|Floor:111,112,113,114,115,116|FREE:ITEM=2521*1|MONEY:-1|DelItem:2522,2523,2524,2597,2598,2599,2600,2601,2602"
        back=b"WARP:1012,13,13|FREE:ITEM=2521*1|MONEY:-1|DelItem:2521,2522,2523,2524,2597,2598,2599,2600,2601,2602,2609"
        args=(2521,[110,37,21],[1012,13,13])
        row=source_contract(issue,out,back,*args)
        self.assertNotIn(2521,row["outbound"]["delete_ids"])
        self.assertIn(2521,row["inbound"]["delete_ids"])
        self.assertFalse(row["negative_money_semantics_verified"])
        with self.assertRaisesRegex(ValueError,"money or target drift"):
            source_contract(issue,out.replace(b"MONEY:-1",b"MONEY:0"),back,*args)
        with self.assertRaisesRegex(ValueError,"deletion scope"):
            source_contract(issue,out,back.replace(b"2521,2522",b"2522"),*args)
    def test_missing_and_ambiguous_symbols_are_not_semantic_proofs(self):
        f=dict(symbol="_NPC_ExChangeManTalked",va=10,instructions=[(10,"call   20 <_NPC_Util_isFaceToFace>"),(15,"test eax,eax"),(17,"je 1a")])
        rows=compiled_screen([f])
        self.assertEqual(rows[f["symbol"]]["focused_call_count"],1)
        self.assertEqual(rows["_NPC_WarpManTalked"]["status"],"SYMBOL_NOT_FOUND")
        with self.assertRaisesRegex(ValueError,"ambiguous"):
            compiled_screen([f,f])
if __name__=="__main__":unittest.main()
