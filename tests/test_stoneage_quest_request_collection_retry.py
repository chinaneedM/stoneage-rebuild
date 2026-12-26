from collections import Counter, defaultdict
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collection_retry as retry


class CollectionDeliveryTests(unittest.TestCase):
    def test_every_item_and_vacancy_visits_all_physical_slots(self):
        positions = defaultdict(Counter)
        for (n, layout, shift), (start, slots, rows) in retry.plans().items():
            self.assertEqual(start.ids, tuple(item for _, item in slots))
            self.assertEqual(start.now, (n,))
            self.assertEqual(len(slots), 14 if layout.endswith("open") else 15)
            for k in range(5, 20):
                positions[n, layout, dict(slots).get(k)][k] += 1
            self.assertEqual(len(rows), 3)
        for (n, name, item), counts in positions.items():
            self.assertEqual(set(counts), set(range(5, 20)))
            self.assertEqual(len(set(counts.values())), 1)
            if item != 2479:
                self.assertEqual(counts[5], 2 if name == f"double-{item}" else 1)
        self.assertEqual(retry.report()["counts"]["attempts"], 675)

    def test_double_copies_cleared_together_but_fillers_survive(self):
        cases = 0
        for (n, layout, _), (_, slots, rows) in retry.plans().items():
            if not layout.startswith("double-"):
                continue
            cases += 1
            wanted = int(layout[7:])
            pair = [k for k, v in slots if v == wanted]
            self.assertEqual(len(pair), 2)
            for row in rows:
                removed = row["cleared"]
                self.assertEqual(sorted(removed), [k for k, v in slots if v != 2479])
                index = removed.index(pair[0])
                self.assertEqual(removed[index:index+2], pair)
        self.assertEqual(cases, 135)

    def test_a_vacancy_can_be_before_or_after_the_first_released_slot(self):
        earlier = []
        for key, (_, slots, (normal, factory, insert)) in retry.plans().items():
            _, layout, _ = key
            candidates = {k for k in range(5, 20) if dict(slots).get(k) != 2479}
            self.assertEqual(normal["inserted"], [min(candidates)])
            self.assertEqual(factory["inserted"], [])
            self.assertEqual(insert["inserted"], [])
            if min(candidates) not in normal["cleared"]:
                self.assertTrue(layout.endswith("open"))
                self.assertNotIn(min(candidates), dict(slots))
                earlier.append(key)
        self.assertEqual(len(earlier), 5)

    def test_missing_issued_item_is_compatible_with_13_delivery(self):
        for name in ("materials", "materials-open"):
            for shift in range(15):
                before, _, rows = retry.plans()[13, name, shift]
                self.assertNotIn(2431, before.ids)
                for i, row in enumerate(rows):
                    self.assertEqual(row["post"][1:], [[], [13], 16, 20])
                    self.assertEqual(len(row["cleared"]), 3)
                    self.assertEqual([v for _, v in row["post"][0] if v != 2479], [] if i else [2450])
                    self.assertEqual(row["changes"][0][1][-2:], [["clear", 13], ["finish", 13]])

    def test_service_observation_is_a_prefix_even_with_all_grant_calls(self):
        for (n, _, _), (_, _, rows) in retry.plans().items():
            if n != 45:
                continue
            for i, row in enumerate(rows):
                self.assertNotIn("post", row)
                self.assertEqual(row["stop"], "_NPC_EventWarpNpc")
                self.assertEqual(row["calls"][-2:], [["clear", 45], ["finish", 45]])
                self.assertEqual(["insert"] in row["calls"], i != 1)
                self.assertEqual(row["requested"], [2765])
                self.assertEqual(len(row["inserted"]), int(i == 0))

    def test_reordered_or_invented_operands_do_not_bind(self):
        public = retry._operands()
        self.assertIsNone(public["chosen"])
        self.assertEqual(public["operands"][-1], (6000, 58, 44))
        with patch.object(retry, "POINTS", (*reversed(retry.POINTS[:3]), retry.POINTS[-1])):
            with self.assertRaises(ValueError):
                retry._operands()
        with patch.object(retry.events, "checked", return_value=b"x" * 1944):
            with self.assertRaises(ValueError):
                retry._operands(".")

    def test_wrong_success_or_service_post_cannot_bind_even_with_a_new_hash(self):
        for idx in (0, -1):
            observed = retry._expand()
            row = observed[idx][2][1]
            row["post"] = observed[0][2][0]["post"]
            with patch.object(retry, "TRACE", retry.digest(observed)), self.assertRaises(ValueError):
                retry._bind(observed)
