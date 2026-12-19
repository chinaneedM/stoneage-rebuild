from unittest import TestCase
from tools.stoneage_map_world_floor40_first_ingress import qualified_rows,SITES
class Floor40IngressTests(TestCase):
    def test_exact_two_unconditional_sources(self):
        rows=qualified_rows()
        self.assertEqual([r["source"][0] for r in rows],[31401,31501])
        self.assertEqual([r["destination"] for r in rows],[[40,1,9],[40,11,18]])
        self.assertTrue(all(r["origin_cell"]["event_low"]==3 for r in rows))
