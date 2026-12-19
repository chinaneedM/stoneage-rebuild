from unittest import TestCase
from tools.stoneage_map_world_floor40_first_ingress import qualified_rows,REGIONAL_SITE

class ThirdIngressTests(TestCase):
    def test_exact_opt_in_scope(self):
        base=qualified_rows()
        extended=qualified_rows(include_regional=True)
        self.assertEqual(len(base),2)
        self.assertEqual(extended[:2],base)
        self.assertEqual(len(extended),3)
        self.assertEqual(extended[-1]["source"],[31301,10,103,10,103])
        self.assertEqual(extended[-1]["destination"],[40,12,1])
        self.assertEqual(REGIONAL_SITE[2],"regional-30301-walk-10-31301")
        self.assertFalse(any(r["source"][0]==6000 for r in extended))
