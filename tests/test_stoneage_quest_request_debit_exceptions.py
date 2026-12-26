from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_debit_exceptions as audit
from tools import stoneage_quest_request_delivery_restart as disk


class NoncanonicalDebits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.collect()
        cls.trials = {(path, tag):row for path, tag, row in cls.doc["trials"]}

    def test_original_rows_remain_unparsed(self):
        self.assertEqual(Counter(row[4] for row in self.doc["lines"]), {"symbolic":6, "empty_last_field":5})
        self.assertEqual(self.doc["roster_stops"], 30)
        self.assertEqual(len(self.trials), 34)
        self.assertFalse(any(self.doc["limits"].values()))
        for path, i, line, section, kind, _ in self.doc["lines"]:
            owner = audit._targets()[path, i]
            self.assertIsNone(owner["terms"])
            self.assertEqual((owner["line"], owner["section"]), (line, section))
            self.assertEqual(kind == "symbolic", path in audit.roster.PATHS)

    def test_blank_is_not_zero_or_omission(self):
        owner = audit._targets()[audit.KING, 1]
        prefix = ",".join(map(str, audit.NUMERIC[audit.KING])).encode()
        for raw in (prefix, prefix+b",0", prefix+b",,", b","+prefix+b",", prefix+b"*1,", b"EVDEL"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                audit._line(owner, raw)
        with self.assertRaises(ValueError):
            audit._line(audit._targets()[audit.roster.PATHS[0], 0], b"EVDEL,")

    def test_duplicate_units_and_order(self):
        for p in audit.SINK:
            self.assertEqual(self.trials[p, "reverse"]["cleared"], list(range(11, 4, -1)))
            self.assertEqual(self.trials[p, "duplicate"]["cleared"], [5, 6])
            for tag, _, _ in audit._cases(p):
                row = self.trials[p, tag]
                self.assertEqual(row["stop"], audit.SERVICE)
                self.assertNotIn("post", row)
        rows = self.trials
        self.assertEqual(rows[audit.KING, "nine"]["cleared"], [10, 11, 12, 13, 5, 6, 7, 8, 9])
        self.assertEqual(rows[audit.KING, "duplicate"]["cleared"], [5, 10, 6, 7, 8, 9])
        for key in ("factory", "insert"):
            row = rows[audit.KING, key]
            self.assertEqual(row["post"], [[], [71], [4, 69, 70, 122, 123], 1, 20])
            self.assertEqual(row["requested"], [1292])
            self.assertEqual(row["inserted"], [])

    def test_overlap_and_lost_award_are_independent(self):
        seen = Counter()
        for tag, state, fault in audit._cases(audit.KING):
            row = self.trials[audit.KING, tag]
            slots, now, end, level, field = row["post"]
            self.assertEqual(row["again"]["post"], row["post"])
            self.assertFalse(row["again"]["changes"])
            self.assertEqual(set(now) & set(end), set(state.now) - {71})
            self.assertEqual(bool(row["inserted"]), not fault)
            seen[bool(set(now) & set(end)), bool(fault)] += 1
            if set(now) & set(end):
                result = audit.Start(tuple(item for _, item in slots), tuple(now), tuple(end), level, field)
                with self.assertRaisesRegex(ValueError, "conflicting"):
                    disk._image("exception-check", result, tuple(map(tuple, slots)), {})
                with self.assertRaises(ValueError):
                    audit._check(audit.KING, state, fault, dict(row, again=None))
        self.assertEqual(seen, {(True, True):6, (True, False):3, (False, True):2, (False, False):3})

    def test_no_service_result_or_reordered_removals(self):
        for path in (audit.SINK[1], audit.KING):
            name, state, fault = next(audit._cases(path))
            row = self.trials[path, name]
            for invalid in (dict(row, cleared=sorted(row["cleared"])), dict(row, post=[]),
                            dict(row, selected=[[True, True]]*3), dict(row, ops=[])):
                with self.assertRaises(ValueError):
                    audit._check(path, state, fault, invalid)

    def test_same_prefix_does_not_identify_a_section(self):
        lines, trials = deepcopy(self.doc["lines"]), deepcopy(self.doc["trials"])
        lines[0], lines[1] = lines[1], lines[0]
        with self.assertRaises(ValueError):
            audit._package(lines, trials)
        trials[0], trials[5] = trials[5], trials[0]
        with self.assertRaises(ValueError):
            audit._package(self.doc["lines"], trials)


if __name__ == "__main__":
    unittest.main()
