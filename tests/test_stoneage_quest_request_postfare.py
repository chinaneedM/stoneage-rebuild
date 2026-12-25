"""Public seams and synthetic cropped-grid controls. No private fixtures."""
import json
from struct import pack_into
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_postfare as post
from tools.stoneage_map_collision_model import ImageCollisionMeta


def _tiny(blocked, *, wall=None, bounds=(0, 0, 3, 3)):
    raw = bytearray(post.LS2MAP_HEADER_SIZE + 4 * 16)
    raw[:6] = post.LS2MAP_MAGIC
    pack_into(">H", raw, 6, 7)
    pack_into(">HH", raw, 40, 4, 4)
    if wall:
        offset = post.LS2MAP_HEADER_SIZE + 32 + 2 * (wall[0] + 4 * wall[1])
        pack_into(">H", raw, offset, 1)
    images = {0: ImageCollisionMeta(0, 1), 1: ImageCollisionMeta(1, 0)}
    with patch.dict(post.MAPS, {7: ("synthetic", 4, 4, bounds, "")}), patch.object(post, "checked", return_value=raw):
        return post._Grid(None, 7, images, {(7, *p) for p in blocked})


class PostfareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = post.source_scope()

    def test_two_branches_share_the_first_crossing(self):
        first, primary, secondary = self.report["segments"]
        self.assertEqual([s["placement"] for s in self.report["segments"]], [2142, 1822, 1824])
        self.assertEqual(first["start"], [31501, 32, 2])
        self.assertEqual(first["trigger"], [31501, 6, 112])
        self.assertEqual(first["landing"], [200, 470, 127])
        for branch, target in ((primary, post.walk.ENTRY), (secondary, post.walk.OTHER)):
            self.assertEqual(branch["start"], first["landing"])
            self.assertEqual(branch["landing"], list(target))
        self.assertEqual([primary["trigger"], secondary["trigger"]], [[200, 98, 425], [200, 99, 425]])
        self.assertEqual(self.report["totals"], [dict(exit=1822, steps=695, cardinal_steps=878),
                                                 dict(exit=1824, steps=693, cardinal_steps=877)])

    def test_bounded_measurements_without_stream_or_payment(self):
        self.assertEqual(json.loads(json.dumps(self.report)), self.report)
        self.assertFalse(any(self.report["limits"].values()))
        big = self.report["floors"][1]
        self.assertEqual(big["inclusive_bounds"], [48, 64, 527, 479])
        self.assertEqual((big["warp_cells"], big["npc_cells"]), (22, 8))
        for s in self.report["segments"]:
            self.assertEqual(set(s), {"placement", "start", "trigger", "landing", "steps", "walk_sha256",
                                      "cardinal_steps", "cardinal_sha256", "endpoint_error_cells"})
            self.assertEqual(s["endpoint_error_cells"], 0)
            self.assertLess(s["steps"], s["cardinal_steps"])

    def test_crop_does_not_wrap_rows_or_probe_unknown_cells(self):
        grid = _tiny({(2, 2)}, bounds=(1, 1, 2, 2))
        self.assertEqual(len(grid.cache), 4)
        self.assertFalse(grid.point((0, 2)))
        self.assertFalse(grid.free((3, 1)))
        self.assertTrue(grid.free((1, 2)))
        self.assertEqual(sum(bool(v) for v in grid.cache), 1)
        grid.images.clear()
        with self.assertRaisesRegex(ValueError, "mapset"):
            grid.free((1, 1))

    def test_both_static_and_occupied_flanks_block_diagonal(self):
        goal = (2, 2)
        for grid in (_tiny({goal}, wall=(2, 1)), _tiny({goal, (1, 2)})):
            with self.assertRaisesRegex(ValueError, "corner"):
                post._replay(grid, (1, 1), goal, [3], True)
            route = post._find(grid, (1, 1), goal, True)
            self.assertEqual(len(route), 2)
            post._replay(grid, (1, 1), goal, route, True)

    def test_warp_landing_can_leave_but_cannot_walk_over_other_warps(self):
        grid = _tiny({(0, 1), (1, 1), (2, 1)})
        with self.assertRaisesRegex(ValueError, "trigger"):
            post._replay(grid, (0, 1), (2, 1), [2, 2], False)
        route = post._find(grid, (0, 1), (2, 1), False)
        self.assertEqual(len(route), 4)
        post._replay(grid, (0, 1), (2, 1), route, False)
        with self.assertRaisesRegex(ValueError, "wrong exit"):
            post._replay(grid, (0, 1), (2, 1), route[:-1], False)

    def test_cropped_failure_cannot_skip_to_landing(self):
        grid = _tiny({(1, 1), (2, 1)}, bounds=(0, 1, 2, 1))
        with self.assertRaisesRegex(ValueError, "retained bounds"):
            post._find(grid, (0, 1), (2, 1), True)

    def test_wrong_step_count_or_digest_rejected(self):
        for wrong in ((117, *post.SAMPLES[2142][1:]), (118, "0" * 64, *post.SAMPLES[2142][2:])):
            with self.assertRaisesRegex(ValueError, "digest or distance"):
                post._report(post._sources(), {**post.SAMPLES, 2142: wrong})


if __name__ == "__main__":
    unittest.main()
