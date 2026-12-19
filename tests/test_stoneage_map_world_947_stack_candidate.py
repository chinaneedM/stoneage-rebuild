from unittest import TestCase
from tools.stoneage_client_hitmap_core import ClientCollisionAttr,ClientCollisionProfile
from tools.stoneage_recovered25_client_collision_provider import normalize_supplements

class ScopedCandidateTests(TestCase):
    def test_scope_and_no_overwrite(self):
        a=ClientCollisionAttr(100,1,1,1,1)
        b=ClientCollisionAttr(101,2,1,1,0)
        base=ClientCollisionProfile({100:a})
        value=normalize_supplements(base,{2,3},{2:{101:b}})
        self.assertEqual(set(value),{2})
        self.assertEqual(set(base.by_map_number),{100})
        with self.assertRaises(ValueError):
            normalize_supplements(base,{2},{2:{100:a}})
        with self.assertRaises(ValueError):
            normalize_supplements(base,{2},{3:{101:b}})
