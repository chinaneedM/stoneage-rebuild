from unittest import TestCase
from tools.stoneage_map_world_1067_warpman_census import classify_branch,verify_return_fee

class WarpManSourceCensusTests(TestCase):
    def test_fee_is_not_free(self):
        raw=b"FREE:\r\nMONEY:300\r\nWARP:31401,92,27\r\n"
        self.assertEqual(verify_return_fee(raw,(31401,92,27))["stone_fee"],300)
        with self.assertRaisesRegex(ValueError,"paid return"):
            verify_return_fee(raw.replace(b"300",b"0"),(31401,92,27))
        with self.assertRaisesRegex(ValueError,"field shape"):
            verify_return_fee(raw+b"MONEY:0\r\n",(31401,92,27))

    def test_separate_hold_categories(self):
        segment={"source_condition_keywords":{},"source_key_occurrences":{"FREE":1,"MONEY":1}}
        self.assertEqual(classify_branch(40,(31401,92,27),segment),"MONEY_DIALOGUE_HELD")
        self.assertEqual(classify_branch(1000,(130,57,13),segment),"UNRESOLVED_130_SERVER_VARIANTS")
        segment["source_condition_keywords"]={"ENDEV":1}
        self.assertEqual(classify_branch(30695,(30689,12,34),segment),"PREDICATES_HELD")
