import json
from unittest import TestCase
from tools.stoneage_map_world_sixteen_stack_extension import select, ROOT, RECEIPT, EXPECTED, HELD
class SixteenStackTests(TestCase):
    def test_receipt_partition(self):
        r=json.loads((ROOT/RECEIPT).read_bytes())
        self.assertEqual(set(select(r)),EXPECTED)
        self.assertEqual(len(EXPECTED),16)
        self.assertEqual(len(HELD),4)
        r["result"]["collision_candidate_floors"].pop()
        with self.assertRaises(ValueError):select(r)
