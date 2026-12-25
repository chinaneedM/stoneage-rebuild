"""The original window index must not silently borrow direct-call effects."""
from collections import Counter
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_outcomes as outcomes
from tools.stoneage_quest_exchange_comparison import PATHS
from tools.stoneage_quest_exchange_outcomes import Outcome, load_outcomes


class WindowOutcomes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load_outcomes()

    def test_all_472_keys_and_first_matches(self):
        expected = {}
        for i, path in enumerate(PATHS["08"]):
            for n in range(16):
                ids = (2469 + i,) * n
                if n < 5:
                    self.assertNotIn((path, ids), self.rows)
                    continue
                k = sum(n < threshold for threshold in (14, 11, 8))
                expected[path, ids] = k, {5: 3, 6: 2, 8: 2}.get(n, 1)
        for path in PATHS["17"]:
            for x in range(16):
                for y in range(16 - x):
                    ids = (2591,) * x + (2590,) * y
                    if x >= 2:
                        expected[path, ids] = 6, 1
                    elif x and y >= 2:
                        expected[path, ids] = 7, 1
                    elif y >= 4:
                        expected[path, ids] = 8, 1
                    else:
                        self.assertNotIn((path, ids), self.rows)
        for n in range(16):
            key = PATHS["28"][0], (2446,) * n
            if n < 10:
                self.assertNotIn(key, self.rows)
            else:
                expected[key] = 0, 1
        self.assertEqual(len(expected), 429)
        self.assertEqual({k: (v.ordinal, v.branch) for k, v in self.rows.items()}, expected)
        self.assertNotIn((PATHS["17"][0], (2590, 2590, 2591)), self.rows)

    def test_no_delimiter_effects_and_distinct_scripts(self):
        self.assertEqual(Counter(r.kind for r in self.rows.values()),
                         dict(accepted=286, ack_only=130, no_accept=13))
        for (path, _), row in self.rows.items():
            if path == PATHS["17"][2]:
                self.assertEqual(row, Outcome(row.ordinal, 1, "ack_only"))
            elif path == PATHS["17"][1] and row.ordinal == 7:
                self.assertEqual(row, Outcome(7, 1, "no_accept"))
            else:
                self.assertEqual((row.kind, row.outer), ("accepted", 1))
        ids = (2591, 2590, 2590)
        self.assertEqual(self.rows[PATHS["17"][0], ids],
                         Outcome(7, 1, "accepted", (), (2592,), (8,), 1, 1))
        with self.assertRaises(FrozenInstanceError):
            self.rows[PATHS["17"][1], ids].kind = "accepted"

    def test_original_slots_and_failed_grants(self):
        counts = Counter()
        for row in self.rows.values():
            self.assertIsInstance(row.cleared, tuple)
            self.assertIsInstance(row.requested, tuple)
            self.assertIsInstance(row.inserted, tuple)
            self.assertTrue(set(row.cleared + row.inserted) <= set(range(5, 20)))
            counts.update(cleared=len(row.cleared), requested=len(row.requested),
                          inserted=len(row.inserted), zero=int(row.grant == 0),
                          partial=int(row.grant == 0 and bool(row.inserted)))
        self.assertEqual(counts, dict(cleared=165, requested=316, inserted=276, zero=40, partial=6))
        path = PATHS["08"][0]
        self.assertEqual(self.rows[path, (2469,) * 13],
                         Outcome(1, 1, "accepted", (), (2472,) * 3, (18, 19), 0, 1))
        self.assertEqual(self.rows[path, (2469,) * 15],
                         Outcome(0, 1, "accepted", (), (2472,), (), 0, 1))
        self.assertEqual(self.rows[PATHS["28"][0], (2446,) * 11],
                         Outcome(0, 1, "accepted", tuple(range(5, 16)), (2449,), (5,), 1, 1))

    def test_both_whole_receipt_pins(self):
        original = Path.read_bytes
        for changed in (outcomes.BOUNDARIES, outcomes.WINDOWS):
            def read(path, target=changed):
                return original(path) + (b" " if path == target else b"")

            with self.subTest(path=changed), patch.object(Path, "read_bytes", read):
                with self.assertRaisesRegex(ValueError, "receipt changed"):
                    load_outcomes()

    def test_each_of_the_fourteen_row_digests_is_checked(self):
        old = json.loads(outcomes.BOUNDARIES.read_bytes())
        new = json.loads(outcomes.WINDOWS.read_bytes())
        files = {f["sha256"]: {s["ordinal"]: s for s in f["sections"]} for f in old["inputs"]["files"]}
        for previous, current in zip(old["observations"], new["observations"], strict=True):
            path = PATHS[current["group"]][current["script_index"]]
            for field in ("prior_projection_sha256", "original_effects_sha256"):
                with self.subTest(path=path, field=field), self.assertRaisesRegex(ValueError, "mismatch"):
                    outcomes._script(path, previous, {**current, field: "0" * 64},
                                     files[previous["script_sha256"]])

    def test_changed_order_cannot_alias_an_existing_row(self):
        real = outcomes._base

        def reverse_bag(q, i):
            for state, branches in real(q, i):
                yield replace(state, items=state.items[::-1]), branches

        with patch.object(outcomes, "_base", reverse_bag), self.assertRaisesRegex(ValueError, "inventory order"):
            load_outcomes()


if __name__ == "__main__":
    unittest.main()
