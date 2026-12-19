from unittest import TestCase
from tools.stoneage_map_world_twenty_visual_candidate import plane_slice, region


class TwentyVisualCandidateTests(TestCase):
    def test_rectangular_event_plane_preserved(self):
        self.assertEqual(plane_slice(tuple(range(12)),4,1,1,2,2),(5,6,9,10))
        p=region(40,4,3,tuple(range(12)),tuple(range(12,24)),tuple(range(24,36)),"a"*64,2,1,radius=1)
        self.assertEqual(p.event_ids,(25,26,27,29,30,31,33,34,35))
        self.assertEqual((p.x1,p.y1,p.x2,p.y2),(1,0,3,2))

    def test_five_residual_partition_matches_pinned_census(self):
        from tools.stoneage_map_world_inventory_audit import ci_result
        from tools.stoneage_map_world_five_residual_visual import candidate_rows, FLOORS
        from copy import deepcopy
        data=ci_result("SOURCE-CENSUS")
        self.assertEqual(set(candidate_rows(data)), FLOORS)
        altered=deepcopy(data)
        next(r for r in altered["outside_client"] if r["floor"]==130)["conflict_count"]=1
        with self.assertRaisesRegex(ValueError,"collision source partition"):
            candidate_rows(altered)
        altered=deepcopy(data)
        altered["outside_client_with_server"]=[999]
        with self.assertRaisesRegex(ValueError,"server overlap"):
            candidate_rows(altered)

    def test_shared_renderer_rejects_wrong_source_before_decoding(self):
        from tools.stoneage_map_world_twenty_visual_candidate import render_candidates
        with self.assertRaisesRegex(ValueError,"DAT candidate identity"):
            render_candidates({"703.dat":b"bad"},{"703.dat":(3,"a"*64)},None,None,None)
        with self.assertRaisesRegex(ValueError,"DAT candidate membership"):
            render_candidates({},{"703.dat":(3,"a"*64)},None,None,None)
