import unittest
from copy import deepcopy
from unittest.mock import patch

from tools import stoneage_quest_request_collection_replacement as replacement


class ImmediateReplacementTests(unittest.TestCase):
    def test_incomplete_subsets_and_vacancies_are_distinct(self):
        starts = list(replacement.seeds())
        self.assertEqual(len(starts), 119)
        self.assertEqual(len({key for key, _, _ in starts}), len(starts))
        for (mask, hole), initial, slots in starts:
            self.assertNotIn(2431, initial.ids)
            self.assertNotIn(mask, (14, 15))
            self.assertEqual(initial.now, (13,))
            self.assertEqual(sum(v != 2479 for v in initial.ids), mask.bit_count())
            if hole is not None:
                self.assertEqual(set(range(5, 20))-dict(slots).keys(), {hole} if hole else set())

    def test_existing_sparse_observations_with_actual_replacement_match(self):
        rows = replacement.events.load_report()["observations"]["13"]["matrix"]
        for mask in replacement.MASKS:
            before, slots, first, _ = replacement.plans()[mask, None, None]
            self.assertEqual(before, replacement.events.subset(13, mask))
            self.assertEqual(first["state"], rows[str(mask)]["post"])
            self.assertEqual(first["inserted"], [5+len(slots)])

    def test_no_attempt_while_full_and_no_invented_failure(self):
        for mask in replacement.MASKS:
            state, slots, first, revisit = replacement.plans()[mask, 0, None]
            self.assertEqual(first["header"], [0, 1, 231])
            self.assertEqual(first["calls"], [])
            self.assertEqual(dict(first["state"][0]), dict(slots))
            self.assertEqual(first, revisit)
            self.assertNotIn((mask, 0, "insert"), replacement.plans())

    def test_an_unchanged_take_flag_does_not_prove_an_item_was_granted(self):
        for (mask, hole, fault), (state, slots, first, revisit) in replacement.plans().items():
            if hole == 0:
                continue
            self.assertEqual(first["header"], [0, 4, 231])
            self.assertEqual(first["calls"][-1], ["take", 13])
            self.assertEqual(first["state"][1:3], [[13], []])
            self.assertEqual(["insert"] in first["calls"], fault != "factory")
            k = hole or (5 + mask.bit_count())
            expected = {**dict(slots), k: 2431}
            self.assertEqual(dict(first["state"][0]), dict(slots) if fault else expected)
            self.assertEqual(dict(revisit["state"][0]), expected)
            self.assertEqual(revisit["inserted"], [k] if fault else [])
            self.assertEqual(revisit["header"], [0, 4, 231] if fault else [0, 12, 232])

    def test_unacknowledged_revisit_is_checked_against_an_independent_projection(self):
        sample = replacement._expand()
        changed = deepcopy(sample)
        changed[0][-1]["state"][0].append([6, 2431])
        with patch.object(replacement, "TRACE", replacement.digest(changed)), self.assertRaises(ValueError):
            replacement._bind(changed)
        self.assertEqual(replacement._expand(), sample)
