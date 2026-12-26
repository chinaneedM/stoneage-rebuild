from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_ticket_window as window


class TicketWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bindings = window._bindings()
        with patch.object(window, "_bindings", return_value=cls.bindings):
            cls.doc = window.report()

    def test_role_and_service_are_separate_from_the_travel_window(self):
        prior = window.service.report()
        self.assertEqual(prior["window"], 271)
        self.assertEqual(self.doc["item"], prior["item"])
        self.assertEqual(self.doc["service_sha256"], prior["observations_sha256"])
        self.assertEqual([site[:3] for site in self.doc["sites"]], prior["counters"])
        self.assertEqual([self.doc[k] for k in ("template", "function_set", "role_type", "callback_slots")],
                         [8, 20, 25, [0, 8, 15]])
        self.assertEqual(self.doc["initial_work"], [[83, 0], [84, 0], [85, 0]])

    def test_direction_and_proximity_are_separate_opening_checks(self):
        self.assertEqual((len(self.doc["openings"]), self.doc["menu_status_stops"]), (26, 12))
        for floor in (4000, 1100):
            for label in ("area", "facing"):
                rows = [r for r in self.doc["openings"] if r[:2] == [floor, label] and r[4] == 1]
                self.assertEqual([(r[2], r[3], r[5], r[6]) for r in rows],
                                 [(1, 2, [1], []), (1, 6, [0], [1]), (2, 2, [1], []),
                                  (2, 6, [0], [2]), (3, 2, [0], [3]), (3, 6, [0], [3])])
                for r in rows[:3]:
                    self.assertEqual(r[7:], [1, 5 if floor == 4000 else 4, [83, 84, 85], 0,
                                             "before_menu_status"])
                self.assertTrue(all(r[7:] == [0, 0, [], None, "return"] for r in rows[3:]))

    def test_non_player_control_stops_before_facing_or_parameters(self):
        controls = [r for r in self.doc["openings"] if r[4] == 2]
        self.assertEqual([r[0] for r in controls], [4000, 1100])
        for r in controls:
            self.assertEqual(r[5:], [[], [], 0, 0, [], None, "return"])

    def test_each_anonymous_original_keyword_stops_at_its_status_boundary(self):
        self.assertEqual(len(self.doc["keywords"]), 24)
        for floor in (4000, 1100):
            buy = [r for r in self.doc["keywords"] if r[:2] == [floor, 1]]
            sell = [r for r in self.doc["keywords"] if r[:2] == [floor, 2]]
            self.assertEqual([r[2] for r in buy], list(range(1, 9)))
            self.assertEqual([r[2] for r in sell], list(range(1, 5)))
            self.assertTrue(all(r[3:] == [[1], [], 1, 2, [84, 83], 1, "before_buy_status"] for r in buy))
            self.assertTrue(all(r[3:] == [[1], [], 1, 3, [], 2, "before_sell_status"] for r in sell))

    def test_independent_callbacks_use_their_own_distance_bound(self):
        self.assertEqual((len(self.doc["replies"]), self.doc["order_stops"]), (24, 6))
        for floor in (4000, 1100):
            for number, choice, stop in ((240, 1, "before_buy_status"), (240, 2, "before_sell_status"),
                                         (242, None, "before_order")):
                rows = [r for r in self.doc["replies"] if r[:3] == [floor, number, choice]]
                self.assertEqual([r[3] for r in rows], [1, 2, 3, 4])
                for r in rows:
                    self.assertEqual(r[4:9], [[], [r[3]], 0, 0, []])
                self.assertEqual([r[9:] for r in rows], [[choice, stop]]*3+[[None, "before_distance_status"]])

    def test_static_continuations_do_not_supply_a_status_or_order_result(self):
        flow = self.doc["static_only"]
        self.assertEqual([flow[k] for k in ("menu_window", "buy_window", "menu_type", "buy_type",
                                           "object_work", "menu_checks_after_status")], [240, 242, 6, 7, 70, [85, 83]])
        self.assertTrue(flow["connection_before_arguments"])
        self.assertEqual([flow[k] for k in ("first_listing_selector", "order_return_one_selector",
                                           "other_order_return_selector")], [[1, -1], [1, 0], [0, -1]])
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertTrue({window.MENU, window.BUY, window.counter.SELECT, window.listener.CONNECTION}
                        .isdisjoint(window._Window.native_functions))

    def test_changed_role_binding_or_promoted_order_is_rejected(self):
        changed = deepcopy(self.bindings)
        changed[1][1] += 1
        with self.assertRaisesRegex(ValueError, "counter bindings"):
            window._collect(changed, window._reference())
        actual = window._reference()
        actual[2][-2][-1] = "ordered"
        with self.assertRaisesRegex(ValueError, "observations"):
            window._collect(self.bindings, actual)

    def test_no_fallback_when_private_source_is_missing(self):
        with patch.object(window, "_bindings", return_value=self.bindings), TemporaryDirectory() as tmp, \
                self.assertRaisesRegex(ValueError, "missing"):
            window.report(tmp)


if __name__ == "__main__":
    unittest.main()
