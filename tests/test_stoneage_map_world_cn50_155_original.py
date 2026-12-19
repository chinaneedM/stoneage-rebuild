from unittest import TestCase
from tools.stoneage_map_world_cn50_155_original import compare_candidate,source_refs

class CN50FullAliasTests(TestCase):
    def test_actual_catalog_scope(self):
        refs,late=source_refs()
        self.assertEqual(len(refs),155)
        self.assertEqual(len(late),155)
        self.assertEqual(sum("adrn_record" in r for r in refs.values()),144)

    def test_conflicting_attributes_rejected(self):
        r=dict(status="STRICT_INDEXED_PIXELS",attr_sha256="a",rd_sha256="b",indices_sha256="c")
        self.assertTrue(compare_candidate(r,r))
        self.assertFalse(compare_candidate(r,{**r,"attr_sha256":"different"}))
