from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_courier_issue as issue


class CourierIssueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = issue.report()
        cls.rows = {(n, case): values for n, case, *values in cls.data["rows"]}
        cls.fixtures = {(n, case): values for n, case, *values in cls.data["fixtures"]}

    def test_four_issuers_two_appearances_per_script(self):
        self.assertEqual(self.data["scripts"], [
            [2622, 1011, 1014, 4224], [2623, 2011, 2014, 12879],
            [2624, 3011, 3014, 12874], [2625, 4011, 4014, 4212]])
        self.assertEqual(len(self.rows), 60)
        self.assertEqual(self.rows.keys(), self.fixtures.keys())
        self.assertEqual(self.data["starter_slots"], [
            [5, 3666], [6, 3678], [7, 3696], [8, 3708], [9, 3726], [10, 3738]])

    def test_first_registered_record_and_last_open_slot(self):
        for n in issue.ROWS:
            self.assertEqual(self.rows[n, "initial"], [1, [1], [8], [[11, 8, n]], 1, [0], 1])
            self.assertEqual(self.rows[n, "unrelated"], [1, [1], [9], [[12, 9, n]], 1, [0], 1])
            self.assertEqual(self.rows[n, "last_slot"], [1, [1], [16], [[19, 16, n]], 1, [0], 1])

    def test_repeat_is_an_isolated_dispatcher_input(self):
        self.assertEqual(self.data["retained_after"]["repeat"], "initial")
        for n in issue.ROWS:
            for case in ("repeat", "same", "other"):
                held, count = self.fixtures[n, case][-2:]
                self.assertEqual(count, 1)
                self.assertIn(held, issue.ROWS)
                self.assertEqual(held == n, case != "other")
                self.assertEqual(self.rows[n, case], [0, [1], [9], [[12, 9, n]], 1, [0], 1])

    def test_full_bag_and_failed_registration_return_different_results(self):
        for n in issue.ROWS:
            self.assertEqual(self.fixtures[n, "full"][-2:], [2427, 9])
            self.assertEqual(self.rows[n, "full"], [1, [0], [], [], 1, [], 0])
            self.assertEqual(self.rows[n, "short_array"], [1, [1], [-1], [], 0, [0], 1])

    def test_retry_only_releases_an_unowned_handle(self):
        self.assertEqual(self.data["retained_after"]["retry"], "short_array")
        self.assertEqual(self.data["retry_released_unowned"], [1, 2427])
        for n in issue.ROWS:
            self.assertEqual(self.fixtures[n, "short_array"], [1, 1, 0, 9, 2427, 1])
            self.assertEqual(self.fixtures[n, "short_array"], self.fixtures[n, "retry"])
            self.assertEqual(self.rows[n, "retry"], [1, [1], [1], [[12, 1, n]], 1, [0], 1])

    def test_level_and_transmigration_predicates(self):
        for n in issue.ROWS:
            self.assertEqual(self.rows[n, "level9"], self.rows[n, "initial"])
            self.assertEqual(self.fixtures[n, "level10"][1:3], [10, 0])
            self.assertEqual(self.fixtures[n, "trans"][1:3], [1, 1])
            for case in ("level10", "trans"):
                self.assertEqual(self.rows[n, case], [0, [1], [8], [[11, 8, n]], 1, [0], 1])

    def test_second_section_has_no_item_command(self):
        self.assertFalse(self.data["stage_two_add_field"])
        for n in issue.ROWS:
            for lv in (10, 19, 20):
                case = "second"+str(lv)
                self.assertEqual(self.fixtures[n, case][:3], [2, lv, 0])
                self.assertEqual(self.rows[n, case], [int(lv < 20), [], [], [], 0, [0], 1])

    def test_scope_stops_at_memory_only(self):
        self.assertFalse(any(self.data["limits"].values()))
        self.assertIsNone(self.data["selected"])
        self.assertFalse({"_NPC_WarpManTalked", "_NPC_WarpManWindowTalked", "_getfdFromCharaIndex",
                          "_CHAR_talkToCli", "__CHAR_warpToSpecificPoint", issue.inv.codec.ENC,
                          issue.inv.codec.DEC} & issue._Issue.native_functions)

    def test_fail_closed_on_changed_slot_mask_or_input(self):
        for field, value in ((2, 0), (3, []), (4, [-1]), (5, [[11, 8, 2623]]), (8, 0)):
            rows = deepcopy(self.data["rows"])
            rows[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                issue._check(rows)
        with patch.dict(issue.ROWS, {2622: (2205, "0"*64)}), self.assertRaises(ValueError):
            issue.report()
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            issue.report(td)
