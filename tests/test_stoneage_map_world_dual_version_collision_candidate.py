from unittest import TestCase
from tools.stoneage_map_world_dual_version_collision_candidate import consensus


class DualCollisionTests(TestCase):
    def test_hash_disagreement_never_admitted(self):
        row=dict(alias=1800,bitmapno=1,atari_x=1,atari_y=1,hit_raw=301,attr_sha256="a",rd_sha256="b")
        cat=dict(tw85_patch_join=dict(rows=[dict(alias=1800,candidates=[row])]),
            catalogs=dict(CN50=[dict(alias=1800,status="CROSS_VERSION_EFFECTIVE_ALIAS_CANDIDATE",
                effective_collision_record=dict(atari_x=1,atari_y=1,hit_raw=301,height_flag=0),
                adrn_record=dict(attr_sha256="different",rd_block_sha256="b"))]))
        self.assertEqual(consensus(cat,dict(rows=[])),{})

    def test_matching_catalog_without_actual_pixel_is_not_admitted(self):
        row=dict(alias=1800,bitmapno=1,atari_x=1,atari_y=1,hit_raw=301,attr_sha256="a",rd_sha256="b")
        cat=dict(tw85_patch_join=dict(rows=[dict(alias=1800,candidates=[row])]),
            catalogs=dict(CN50=[dict(alias=1800,status="CROSS_VERSION_EFFECTIVE_ALIAS_CANDIDATE",
                effective_collision_record=dict(atari_x=1,atari_y=1,hit_raw=301,height_flag=0),
                adrn_record=dict(attr_sha256="a",rd_block_sha256="b"))]))
        self.assertEqual(consensus(cat,dict(rows=[])),{})
