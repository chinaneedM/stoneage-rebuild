import unittest
from tools.stoneage_character_npc_shop_reference import stock_rows,stock_text,shop_tag

class ShopReferenceTests(unittest.TestCase):
    def test_source_order_and_missing_no_fabrication(self):
        table={1:{"marked":False},3:{"marked":True}}
        self.assertEqual(stock_rows([[1,3],[1,1]],table),[[1,"DEFINED"],[2,"MISSING"],[3,"MARKED"],[1,"DEFINED"]])
        with self.assertRaises(ValueError):stock_rows([[1,1001]],table)
    def test_read_only_no_list(self):
        row={"name":"test","has_list":False,"items":[]}
        self.assertIn("无 ItemList",stock_text(row))
        self.assertIn("不执行交易",stock_text(row))
        self.assertNotEqual(shop_tag(("a",0)),shop_tag(("a",1)))
if __name__=="__main__":unittest.main()
