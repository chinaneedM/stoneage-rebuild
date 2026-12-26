from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_blank as blank


class RoomBlankTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = blank.report()

    def test_empty_set_still_creates_actor_and_linked_object(self):
        rows = self.data["rows"]
        self.assertEqual(len(rows), 6)
        self.assertEqual([self.data[k] for k in ("template", "slots", "talk_slot")], [40, 19, 8])
        sites = [[3014, 13, 13], [3014, 17, 13], [4014, 18, 13]]
        for site, first, second in zip(sites, rows[::2], rows[1::2], strict=True):
            self.assertEqual(first[:4], [site, [40], [-1], 0])
            self.assertEqual(second[:4], [site, [11, 40], [26, -1], 1])
            for row in (first, second):
                self.assertEqual(row[4:6], [-1, 0])
                self.assertEqual(row[6:], [1, 0, 2, []])

    def test_only_one_reachable_directed_pose_scans_an_empty_table(self):
        self.assertEqual(self.data["touches"], [
            [3014, 2, [15, 16], 6, False, "area", [[13, 13], [17, 13]]],
            [3014, 4, [15, 16], 2, False, "area", [[13, 13], [17, 13]]],
            [4014, 6, [18, 16], 2, True, "area", [[18, 13]]]])

    def test_no_dispatch_or_runtime_claims(self):
        self.assertTrue({blank.GET, blank.COPY, blank.occupants.ACTIVATE, blank.occupants.INIT}
                        <= blank._Blank.native_functions)
        self.assertFalse({blank.occupants.listener.order.TALK, blank.occupants.listener.SLOTS[8],
                          blank.occupants.listener.SLOTS[15]} & blank._Blank.native_functions)
        self.assertIsNone(self.data["selected"])
        self.assertFalse(any(self.data["limits"].values()))

    def test_inherited_set_slot_or_missing_actor_rejected(self):
        for field, changed in ((2, [26, 26]), (3, 0), (4, 26), (5, 1),
                               (6, -1), (7, -1), (8, 28), (9, [8])):
            rows = deepcopy(self.data["rows"])
            rows[1][field] = changed
            with self.subTest(field=field), self.assertRaises(ValueError):
                blank._check(rows)

    def test_incomplete_source_or_unverified_tile_rejected(self):
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            blank.report(td)
        sites = deepcopy(blank.SITES)
        sites[0][3][0] = 5001
        with patch.object(blank, "SITES", sites), self.assertRaises(ValueError):
            blank.report()


if __name__ == "__main__":
    unittest.main()
