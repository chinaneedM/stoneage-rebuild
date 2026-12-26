from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_flag_masks as audit


class FlagMasks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(audit, "sources", side_effect=AssertionError("private read")):
            cls.report = audit.report()
        cls.rows = cls.report["entries"]

    def test_all_packed_inputs_have_an_independent_preimage(self):
        self.assertEqual(self.report["bit_items"], [*range(19633, 19641), 19645])
        self.assertEqual([r["mask"] for r in self.rows], list(range(512)))
        for mask, row in enumerate(self.rows):
            bits = [n for i, n in enumerate(self.report["bit_items"]) if mask & (1 << i)]
            slots = [[pos, n] for pos, n in enumerate(bits, 5)]
            self.assertEqual(row["before"], [slots, [71], [4, 69, 70], 1, 20])
            self.assertEqual(row["trace"]["stop"], "return")
            self.assertIs(row["trace"]["decline"], False)
        for value in (-1, True, 1.0, "1", 512):
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit._start(value)
        self.assertFalse(any(self.report["limits"].values()))

    def test_first_matching_groups_and_priority(self):
        selections = [tuple(r["trace"]["selected"][0]) for r in self.rows]
        self.assertEqual(Counter(selections), {
            (1, 1): 16, (2, 1): 128, (2, 2): 64, (2, 3): 32, (2, 4): 16,
            (3, 1): 16, (4, 1): 112, (4, 2): 64, (4, 3): 32, (4, 4): 16, (5, 1): 16})
        # Adding 19645 changes selection even when the first four are present.
        self.assertEqual([selections[n] for n in (15, 271, 511)], [(3, 1), (2, 1), (1, 1)])
        self.assertEqual([selections[n] for n in (3, 6, 12, 8)], [(4, 1), (4, 2), (4, 3), (4, 4)])
        self.assertEqual([selections[n] for n in (256, 272, 305, 368)], [(2, 1), (2, 2), (2, 3), (2, 4)])

    def test_no_effect_at_480_inputs_including_confirmation(self):
        unchanged = [r for r in self.rows if r["trace"]["post"] == r["before"]]
        self.assertEqual(len(unchanged), 480)
        for row in unchanged:
            trace = row["trace"]
            self.assertFalse(any(trace[k] for k in ("cleared", "inserted", "changes", "requested")))
            ordinal = trace["selected"][0][0]
            self.assertIn(ordinal, (2, 4, 5))
            self.assertEqual(trace["replies"], [32]*6 + [4, 1] if ordinal == 5 else [4])

    def test_all_first_four_cases_keep_the_physical_remainder(self):
        old = audit._load(audit.prior.NAME, audit.prior.BLOB)
        self.assertEqual(self.rows[255]["trace"], dict(old["routes"]["normal"]["rows"][0], decline=False))
        for mask in range(15, 256, 16):
            row = self.rows[mask]
            trace = row["trace"]
            self.assertEqual(trace["cleared"], [5, 6, 7, 8])
            self.assertEqual(trace["post"][0], [[5, 19645], *row["before"][0][4:]])
            self.assertEqual(trace["post"][1:], row["before"][1:])
            self.assertEqual(trace["changes"], [[4, [["remove"]]*4 + [["create"], ["insert"]]]])

    def test_final_cases_remove_five_to_nine_slots(self):
        counts = Counter()
        for row in self.rows[496:]:
            trace = row["trace"]
            count = len(row["before"][0])
            counts[count] += 1
            self.assertEqual(trace["cleared"], list(range(5, 5 + count)))
            self.assertEqual(trace["requested"], [1292])
            self.assertEqual(trace["inserted"], [5])
            self.assertEqual(trace["changes"], [[2, [["remove"]]*count +
                             [["create"], ["insert"], ["finish", 122], ["finish", 123]]]])
            self.assertEqual(trace["post"], [[[5, 1292]], [71], [4, 69, 70, 122, 123], 1, 20])
        self.assertEqual(counts, {5: 1, 6: 4, 7: 6, 8: 4, 9: 1})

    def test_round_trip_and_noncanonical_witness_refusal(self):
        doc, expanded = audit._package(observed=self.rows)
        self.assertEqual(doc, audit.collect())
        self.assertEqual(doc["entries_sha256"], audit.digest(self.rows))
        self.assertEqual(expanded, self.rows)
        self.assertEqual([r["mask"] for r in doc["witnesses"]],
                         [0, 1, 2, 4, 8, 15, 256, 272, 304, 368, 496])
        for replacement in (self.rows[3], self.rows[2], dict(self.rows[1], mask=True)):
            bad = deepcopy(doc)
            bad["witnesses"][1] = replacement
            with self.assertRaisesRegex(ValueError, "witness"):
                audit._package(receipt=bad)
        for changed in (dict(entries_sha256="0"*64), dict(sections=doc["sections"][::-1]),
                        dict(witnesses=doc["witnesses"][:-1]), dict(bit_items=doc["bit_items"][::-1])):
            with self.assertRaises(ValueError):
                audit._package(receipt=dict(doc, **changed))

    def test_corrupted_nonwitness_cannot_be_hidden_by_compression(self):
        for mask, key, value in ((3, "selected", [[4, 2], None]), (511, "cleared", list(range(5, 10))),
                                 (255, "post", self.rows[15]["trace"]["post"]), (7, "decline", 0),
                                 (271, "replies", []), (510, "stop", "interrupted")):
            bad = list(self.rows)
            bad[mask] = dict(bad[mask], trace=dict(bad[mask]["trace"], **{key: value}))
            with self.subTest(mask=mask), self.assertRaisesRegex(ValueError, "reconstruction"):
                audit._package(observed=bad)
        for mutation in (self.rows[:-1], self.rows + [self.rows[-1]], self.rows[::-1]):
            with self.assertRaises(ValueError):
                audit._package(observed=mutation)
