"""Public receipt checks for intermediate ACCEPT sections."""
import unittest
from collections import Counter
from copy import deepcopy

from tools import stoneage_quest_request_intermediate as intermediate


class IntermediateEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = deepcopy(intermediate.report()["entries"])
        cls.rows = {tuple(r["key"]): r for r in cls.entries}

    def test_section_counts_do_not_multiply_by_group_or_trial(self):
        self.assertEqual(len(self.entries), len(self.rows))
        self.assertEqual(Counter(r["number"] for r in self.entries),
                         {4: 1, 6: 2, 7: 1, 17: 1, 20: 1, 21: 5, 27: 1, 28: 69, 46: 1})
        self.assertEqual(Counter(r["status"] for r in self.entries),
                         dict(inserted=77, unchanged=2, declined=1, opening_only=2))
        self.assertEqual(sum(len(r["groups"]) for r in self.entries), 83)
        for key, row in self.rows.items():
            with self.subTest(key=key):
                self.assertEqual(row["groups"], sorted(set(row["groups"])))
                self.assertEqual(bool(row["witnesses"]), row["status"] != "opening_only")
                for w in row["witnesses"]:
                    self.assertIn(w["group"], row["groups"])
                    self.assertEqual(len(w["before"]), 5)
                    self.assertEqual(len(w["post"]), 5)

    def test_station_decline_and_retained_item_are_distinct(self):
        refusal = self.rows["giiru/event/ev28_21", 2]
        self.assertEqual(refusal["status"], "declined")
        declined, = refusal["witnesses"]
        self.assertEqual(declined["before"], declined["post"])
        self.assertEqual((declined["requested"], declined["inserted"]), ([], []))
        retained, = self.rows["giiru/event/ev28_23", 0]["witnesses"]
        self.assertEqual(retained["before"][0], [[5, 2515]])
        self.assertEqual(retained["cleared"], [])
        self.assertEqual(retained["post"][0], [[5, 2515], [6, 2516]])

    def test_five_continuous_station_returns_also_have_independent_inputs(self):
        stations = {key: row for key, row in self.rows.items() if row["number"] == 28}
        selected = {(f"giiru/event/ev28_{i}", 2) for i in (5, 8, 12, 15, 19)}
        for key, row in stations.items():
            origins = Counter(w["origin"] for w in row["witnesses"])
            self.assertEqual(origins["independent"], 1, key)
            self.assertEqual(origins["interval"], int(key in selected), key)
        bag = []
        for slot, site in enumerate((5, 8, 12, 15, 19), 5):
            row = stations[f"giiru/event/ev28_{site}", 2]
            trial, = (w for w in row["witnesses"] if w["origin"] == "interval")
            self.assertEqual(trial["before"][0], bag)
            self.assertEqual(trial["inserted"], [slot])
            bag.append([slot, 2507 + 2 * (slot - 5)])
            self.assertEqual(trial["post"][0], bag)

    def test_21_openings_are_distinct_from_unchanged_returns(self):
        for path, ordinal in (("event20_1", 3), ("event20_6", 1)):
            row = self.rows["jaruga/event/" + path, ordinal]
            self.assertEqual((row["status"], row["witnesses"]), ("opening_only", []))
        for path, ordinal in (("event20_1", 0), ("event20_5", 1)):
            row = self.rows["jaruga/event/" + path, ordinal]
            self.assertEqual(row["status"], "unchanged")
            for w in row["witnesses"]:
                self.assertEqual(w["before"], w["post"])
        later, = self.rows["jaruga/event/event20_6", 0]["witnesses"]
        self.assertEqual(later["origin"], "independent")
        self.assertEqual(later["before"], [[], [21], [20, 22], 1, 20])
        self.assertEqual(later["post"][0], [[5, 2488]])

    def test_17_replacement_already_has_the_active_flag(self):
        self.assertNotIn(("jaruga/event/event17_4", 1), self.rows)
        replacement, = self.rows["jaruga/event/event17_4", 0]["witnesses"]
        self.assertEqual(replacement["origin"], "independent")
        self.assertEqual(replacement["before"], [[], [17], [], 1, 20])
        self.assertEqual(replacement["post"], [[[5, 2505]], [17], [], 1, 20])

    def test_6_one_item_refill_does_not_issue_the_pair(self):
        pair = self.rows["jaruga/event/event06_2", 0]["witnesses"]
        refill = self.rows["jaruga/event/event06_2", 2]["witnesses"]
        self.assertTrue(any(w["requested"] == [2414, 2414] and w["inserted"] == [5, 6] for w in pair))
        self.assertTrue(any(w["before"][0] == [[5, 2414]] and w["requested"] == [2414]
                            and w["inserted"] == [6] for w in refill))

    def test_27_same_bag_does_not_hide_the_reused_slot(self):
        trials = self.rows["giiru/event/giruev2_2", 3]["witnesses"]
        self.assertCountEqual([w["cleared"] for w in trials], [[], [6]])
        for w in trials:
            self.assertEqual(w["before"][0], [[5, 2534]] + ([[6, 2536]] if w["cleared"] else []))
            self.assertEqual(w["inserted"], [6])
            self.assertEqual(w["post"][0], [[5, 2534], [6, 2535]])

    def test_46_distinguishes_empty_bag_and_one_or_two_debits(self):
        row = self.rows["jaruga/event/hekisei03", 1]
        self.assertEqual(row["groups"], [1, 2])
        trials = row["witnesses"]
        self.assertEqual({tuple(w["cleared"]) for w in trials}, {(), (5,), (5, 6)})
        continuous = [w for w in trials if w["origin"] == "interval"]
        self.assertCountEqual([w["before"][2] for w in continuous], [[4, 39], [4, 40], [4, 42]])
        for w in continuous:
            self.assertEqual((w["group"], w["before"][0], w["cleared"]), (2, [], []))
            self.assertEqual(w["post"][0], [[5, 2769]])

    def test_mutating_nested_results_cannot_change_a_later_report(self):
        data = intermediate.report()
        row = next(r for r in data["entries"] if r["number"] == 27)
        row["groups"].clear()
        row["witnesses"][0]["post"][0].clear()
        self.assertEqual(intermediate.report()["entries"], self.entries)


class IntermediateRejections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = intermediate.report()["entries"]
        cls.exchange, = (r for r in rows if r["number"] == 27)
        cls.before = next(w["before"] for w in cls.exchange["witnesses"] if w["cleared"])
        cls.raw = intermediate.split.load_report()["observations"]["exchange_both"][1]

    def reject(self, **changes):
        row = dict(self.raw, **changes)
        with self.assertRaises(ValueError):
            intermediate._compare(self.exchange, self.before, row)

    def test_cannot_turn_a_stop_or_different_group_into_a_return(self):
        self.reject(stop="_NPC_RandItemGet")
        self.reject(selected=[[3, 2]] * 3)
        self.reject(selected=[[3, 1], [3, 1], [2, 1]])
        self.reject(selected=[[3, True]] * 3)
        self.reject(replies=[4, True])
        self.reject(replies=[8])

    def test_cannot_keep_the_result_and_hide_the_cost(self):
        self.reject(cleared=[])
        self.reject(cleared=[6, 6])
        self.reject(cleared=[6.0])
        self.reject(inserted=[6, 7])
        self.reject(inserted=[6.0])
        self.reject(changes=[[2, [["create"], ["insert"]]]])
        self.reject(post=[[[5, 2534], [6, 2535]], [], [27], 30, 20])

    def test_neither_a_source_number_nor_a_new_slot_is_an_observation(self):
        self.reject(requested=[2533], post=[[[5, 2534], [6, 2533]], [27], [], 30, 20])
        self.reject(inserted=[7], post=[[[5, 2534], [7, 2535]], [27], [], 30, 20])
        self.reject(post=[[[5, 2534], [5, 2534], [6, 2535]], [27], [], 30, 20])

    def test_unreturned_service_is_not_allocated_to_an_opening(self):
        controls = intermediate.report()["controls"]
        self.assertEqual((controls["service_receipts"], controls["services_inside"]), (63, 0))
        self.assertEqual(controls["independent_callers"]["21"], 22)
        self.assertEqual(len(controls["held_46"]["same_post_as"]), 5)
        self.assertNotIn("items1-2769", controls["held_46"]["same_post_as"])


class IntermediateOrigins(unittest.TestCase):
    def test_equal_images_keep_their_actual_successor(self):
        doc = intermediate.compare()
        self.assertEqual(doc["recorded_contacts"], 57)
        self.assertEqual(doc["matched"], {"interval": 4, "prefix": 2, "independent": 72})
        self.assertEqual(Counter(tuple(o["differs"]) for row in doc["differences"] for o in row["openings"]),
                         {("slots", "ended"): 5, ("ended",): 5, ("slots",): 4,
                          ("level",): 1, ("slots", "level"): 1})
        gaps = {r["opening"]: r for r in doc["gaps"]}
        self.assertEqual(set(gaps), {31, 37, 162})
        self.assertFalse(any(r["followed_by_section"] for r in gaps.values()))
        self.assertEqual(gaps[37]["same_image"], [])
        twenty, = gaps[31]["same_image"]
        station, = gaps[162]["same_image"]
        self.assertEqual(twenty["key"], ["jaruga/event/event20_1", 2])
        self.assertEqual(twenty["next_key"], ["jaruga/event/event20_2", 1])
        self.assertEqual(station["key"], ["giiru/event/ev28_0", 0])
        self.assertEqual(station["next_key"], ["giiru/event/ev28_5", 2])
