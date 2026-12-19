from unittest import TestCase
from tools.stoneage_map_world_residual_50_collision import seed,equal_cn50,qualify
from tools.stoneage_server_static_map import parse_mapset_collision_profile

class Residual50Tests(TestCase):
    def test_scope(self):
        q,a=seed()
        self.assertEqual((len(q["rows"]),len(a)),(50,2069))

    def test_effective_catalog_requires_all_identity_fields(self):
        a=dict(alias=100,bitmapno=5,atari_x=1,atari_y=1,hit_raw=1,height_flag=0,
               attr_sha256="a",rd_sha256="b")
        c=dict(status="CROSS_VERSION_EFFECTIVE_ALIAS_CANDIDATE",
               adrn_record=dict(attr_sha256="a",rd_block_sha256="b"),
               effective_collision_record={k:a[k] for k in ("bitmapno","atari_x","atari_y","hit_raw","height_flag")})
        self.assertTrue(equal_cn50(c,a))
        c["effective_collision_record"]["atari_x"]=2
        self.assertFalse(equal_cn50(c,a))
