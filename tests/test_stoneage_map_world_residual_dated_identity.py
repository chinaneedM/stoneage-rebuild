from unittest import TestCase
from tools.stoneage_map_world_residual_dated_identity import audit

class DatedIdentityTests(TestCase):
    def test_dated_partition(self):
        r=audit()
        self.assertEqual(r["june_exact"],170)
        self.assertEqual(r["december_counts"],{"EXPLICIT_DIFFERENT":54,"NO_EXPLICIT_ROW":116})
        self.assertFalse(r["official_deployment_verified"])
        self.assertFalse(r["original_bytes_reextracted"])
        self.assertTrue(all(x["name"] is None for x in r["rows"]))
        self.assertTrue(all((x["december_sha256"] is not None)==(x["december_status"]=="EXPLICIT_DIFFERENT") for x in r["rows"]))
        self.assertEqual(r["new_active_edges"],0)
