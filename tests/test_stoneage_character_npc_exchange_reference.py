import unittest
from tools.stoneage_character_npc_exchange_reference import classify_block,exchange_text,exchange_tag

class ExchangeReferenceTests(unittest.TestCase):
    def test_classification_not_eligibility(self):
        block=dict(source_End_found=True,raw_type="ACCEPT",event_number=-1,end_set_flags=[],
                   has_noninteger_operation_arguments=[],source_operations={"EVENT":1,"GetItem":1,"DelItem":1},
                   condition_keywords={"ITEM":1,"LV":1},item_numeric_refs={"GetItem":[5],"DelItem":[7]})
        self.assertEqual(classify_block(block),"ITEM_ONLY_ACCEPT_REVIEW")
        self.assertEqual(classify_block(dict(block,event_number=2)),"COMPLEX_ACCEPT_SOURCE_BRANCH")
        self.assertEqual(classify_block(dict(block,condition_keywords={"NOWEV":1})),"COMPLEX_ACCEPT_SOURCE_BRANCH")
        self.assertEqual(classify_block(dict(block,raw_type="MESSAGE")),"NON_ACCEPT_SOURCE_BRANCH")
        self.assertEqual(classify_block(dict(block,source_End_found=False)),"SOURCE_CONTROL_HELD")
    def test_no_fabrication_or_mutation(self):
        row={"indexed":False,"sections":[]}
        self.assertIn("不猜测交换内容",exchange_text(row))
        self.assertIn("不扣除/发放",exchange_text(row))
        self.assertNotEqual(exchange_tag(("a",0)),exchange_tag(("a",1)))
if __name__=="__main__":unittest.main()
