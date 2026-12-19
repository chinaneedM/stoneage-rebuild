from unittest import TestCase
from tools.stoneage_server_static_map import RecoveredServerStaticMap
from tools.stoneage_map_world_floor147_variants import compare_at_literal_origin,VARIANTS

class Floor147VariantsTests(TestCase):
    def test_literal_coordinates_use_each_stride(self):
        a=RecoveredServerStaticMap(147,2,2,(1,2,3,4),(0,0,0,0),"a"*64)
        b=RecoveredServerStaticMap(147,3,2,(1,2,9,3,8,9),(0,0,9,0,1,9),"b"*64)
        self.assertEqual(compare_at_literal_origin(a,b),
                         dict(literal_common_rectangle=[2,2],tile_diff_cells=1,
                              object_diff_cells=1,alignment_verified=False))
    def test_two_variants_have_distinct_pins(self):
        self.assertEqual(set(VARIANTS),{"extra/147","family/147"})
        self.assertEqual(len({v[1] for v in VARIANTS.values()}),2)
