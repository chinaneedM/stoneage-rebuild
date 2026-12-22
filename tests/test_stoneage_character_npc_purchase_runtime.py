import unittest
from tools.stoneage_character_npc_purchase_runtime import qualify_buy,item_view,quote
from tools.stoneage_itemset_schema_probe import INDEX

class PurchaseRuntimeTests(unittest.TestCase):
    def test_source_gates(self):
        raw=b"ItemList: 42\nbuy_msg:buy\nbuy_rate:1.5"
        items=[dict(item_id=42,status="DEFINED")]
        self.assertEqual(qualify_buy(raw,items),(1.5,"ordinary"))
        for suffix in (b"\nCostFame:1",b"\nChangeItemCost:1",b"\n#EVENT",b"\nUnknown:1"):
            self.assertIsNone(qualify_buy(raw+suffix,items)[0])
        self.assertEqual(qualify_buy(raw+b"\nsellonly_msg:x",items),(1.5,"ordinary"))
        self.assertIsNone(qualify_buy(raw,items*2)[0])
        self.assertIsNone(qualify_buy(raw,[dict(item_id=42,status="MISSING")])[0])
    def test_no_init_callback_and_no_undefined_price(self):
        s=dict(name="fixture",marked=False,cost="10",type="16",level="0",alias=100,sha256="fixture")
        f=[b""]*94
        self.assertIsNotNone(item_view(s,(1,0,b"",f)))
        f[INDEX["initfunc"]]=b"unverified"
        self.assertIsNone(item_view(s,(1,0,b"",f)))
        self.assertIsNone(quote({},42))
if __name__=="__main__":unittest.main()
