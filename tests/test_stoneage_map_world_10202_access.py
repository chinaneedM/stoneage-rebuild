import unittest
from hashlib import sha256
from tools.stoneage_map_world_10202_access import literal_gate

class AccessSourceTests(unittest.TestCase):
    def test_exact_predicate_and_destination(self):
        for cond in (b"ITEM=2422", b"LV>29"):
            digest = sha256(cond).hexdigest()
            good = b"FREE:"+cond+b"|MONEY:-1|WARP:10204,2,6"
            literal_gate(good, cond, (10204,2,6), digest)
            for bad in (good+b"|FREE:"+cond, good.replace(b"-1",b"0"),
                        good.replace(b"2,6",b"2,7"), good.replace(cond,cond+b"x")):
                with self.assertRaises(ValueError):
                    literal_gate(bad, cond, (10204,2,6), digest)
            with self.assertRaises(ValueError):
                literal_gate(good, cond, (10204,2,6), "wrong")
