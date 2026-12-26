from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_two_starter as starter


class StarterItems(unittest.TestCase):
    def test_missing_entries_do_not_reserve_slots(self):
        result = starter.report()
        self.assertEqual(result["missing"], list(range(2993, 3000)))
        self.assertEqual(result["first_copy"], 3666)
        self.assertEqual(result["success_counts_by_occupied"], [1, 6, 15, 20, 15, 6, 1])
        self.assertFalse(any(result["limits"].values()))
        for mask, stop, requested, missed, slots, lookups in starter._sequence()[1:]:
            self.assertEqual(stop, "end")
            self.assertEqual(requested, [*missed, *starter.q.PRESENT])
            self.assertEqual([k for k, _ in slots], list(range(5, 5+mask.bit_count())))
            self.assertEqual(lookups[-2:], [13, 14])

    def test_independent_capacity_branches(self):
        result = starter.report()
        for b, rows in result["contacts"]:
            self.assertIn(b, (3, 4))
            self.assertEqual(rows[1]["inserted"], [11])
            self.assertEqual(rows[2]["cleared"], [11])
            self.assertEqual(rows[2]["inserted"], [11])
            self.assertEqual(rows[4]["post"][0][6:], [[11, 2427], [12, 2414], [13, 2414]])
            self.assertEqual(rows[5]["post"][0][6:], [[11, 2427], [12, 2505]])
            for row in rows:
                self.assertEqual(row["post"][0][:6], result["all_six_slots"])
                self.assertEqual(row["post"][-2:], [1, 60])

    def test_no_lost_grant_guessed_success_or_wrong_followup(self):
        for fault in ("miss", "grant", "hole", "done", "flag"):
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                loops, cases = deepcopy(starter._sequence()), starter._contacts()
                if fault == "miss":
                    loops[0][3].pop()
                elif fault == "grant":
                    loops[0][4].append([5, 2993])
                elif fault == "hole":
                    loops[-1][4][-1][0] += 1
                elif fault == "done":
                    cases[0][1][4]["post"][2].append(6)
                else:
                    cases[1][1][5]["post"][1] = [6]
                starter._check(loops, cases)

    def test_private_reference_required(self):
        with TemporaryDirectory() as td, self.assertRaises(ValueError):
            starter.report(td)
