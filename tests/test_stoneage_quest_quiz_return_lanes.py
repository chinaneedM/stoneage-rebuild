"""Numerical regression cases for the terminal corridor direction conflict."""
import unittest
from copy import deepcopy

from tools import stoneage_quest_quiz_return_lanes as lanes


class ReturnLanes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geometry = lanes.lines(lanes.GEOMETRY)
        cls.order = lanes.lines(lanes.ORDER)
        cls.warp = lanes.evidence.pinned(*lanes.evidence.PINS["warp"])

    def test_reciprocal_record_does_not_guarantee_reciprocal_step(self):
        rows = lanes.audit(self.geometry, self.order, self.warp)
        self.assertEqual([r["returned"][0] for r in rows], [809,809,809,809,849,849])
        self.assertEqual([r["forward"] for r in rows if r["selected"] != r["reciprocal"]],
                         [3196,3198])

    def test_do_not_normalize_829_destination(self):
        altered = [s.replace("destination=810,", "destination=830,") if "source=829," in s else s
                   for s in self.geometry]
        with self.assertRaisesRegex(ValueError, "terminal geometry"):
            lanes.audit(altered, self.order, self.warp)

    def test_do_not_flip_order_or_hide_later_blocks(self):
        for order in ([s.replace("first_placement=3139", "first_placement=3197") for s in self.order],
                      [s for s in self.order if "|placement=3199|" not in s]):
            with self.assertRaisesRegex(ValueError, "810 order"):
                lanes.audit(self.geometry, order, self.warp)

    def test_new_830_target_invalidates_source_gap(self):
        warp = deepcopy(self.warp)
        warp["source_control_segments"][0]["source_warp_coordinate_triples"].append([830,28,27])
        with self.assertRaisesRegex(ValueError, "WarpMan"):
            lanes.audit(self.geometry, self.order, warp)


if __name__ == "__main__":
    unittest.main()
