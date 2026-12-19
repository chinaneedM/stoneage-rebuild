from copy import deepcopy
from unittest import TestCase
from tools.stoneage_map_world_inventory_audit import ci_result
from tools.stoneage_map_world_server_residual_visual import partition, server_region
from tools.stoneage_server_static_map import RecoveredServerStaticMap
from tools.stoneage_recovered25_region_payload import EVENT_PLANE_SEPARATE, SERVER_LS2MAP_TWO_PLANE


class ServerResidualVisualTests(TestCase):
    def test_exact_partition_and_divergent_hold(self):
        data=ci_result("SOURCE-CENSUS")
        rows=partition(data)
        self.assertEqual(len(rows),66)
        self.assertEqual(len(rows[147]["copies"]),2)
        self.assertEqual(sum(len(r["copies"])==1 for r in rows.values()),65)
        bad=deepcopy(data)
        next(r for r in bad["outside_server_only"] if r["floor"]==147)["copies"].pop()
        with self.assertRaisesRegex(ValueError,"divergent partition"):
            partition(bad)

    def test_server_region_never_fabricates_event_plane(self):
        m=RecoveredServerStaticMap(830,4,3,tuple(range(12)),tuple(range(12,24)),"a"*64)
        region=server_region(m,2,1,radius=1)
        self.assertEqual(region.tile_ids,(1,2,3,5,6,7,9,10,11))
        self.assertIsNone(region.event_ids)
        self.assertEqual(region.event_plane_status,EVENT_PLANE_SEPARATE)
        self.assertEqual(region.source_kind,SERVER_LS2MAP_TWO_PLANE)
