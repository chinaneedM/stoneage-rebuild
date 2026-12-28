from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_auxiliary_writers as audit


class AuxiliaryWriters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}

    def test_only_literal_receipt_positions_count(self):
        self.assertEqual(tuple(self.rows), (330, 575, 807, 818, 1011, 1018, 1025, 1053))
        self.assertEqual([r["flags"] for r in self.rows.values()],
                         [[53], [22], [122, 123], [71], [55], [56], [57], [47]])
        self.assertEqual({i: len(r["observed_returns"]) for i, r in self.rows.items()
                          if r["observed_returns"]}, {330: 38, 807: 18})
        seen, docs = set(), {}
        for r in self.rows.values():
            for ref in r["observed_returns"]:
                key = ref["source"], ref["blob"]
                if key not in docs:
                    docs[key] = audit._load(*key)
                trace = docs[key]
                for token in ref["position"]:
                    trace = trace[token]
                self.assertEqual(audit.digest(trace), ref["trace"])
                self.assertEqual((trace["stop"], trace["post"]), ("return", ref["post"]))
                self.assertEqual(trace["selected"][-1], [r["ordinal"], 1])
                self.assertEqual(ref["finish"], r["flags"])
                seen.add((key, tuple(ref["position"])))
        self.assertEqual(len(seen), self.doc["summary"]["observed_returns"])
        self.assertEqual((len(seen), self.doc["summary"]["finish_calls"]), (56, 74))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_short_material_grants_do_not_erase_flag_calls(self):
        refs = self.rows[330]["observed_returns"]
        self.assertEqual(Counter(len(r["inserted"]) for r in refs), {0: 6, 1: 5, 2: 4, 3: 23})
        self.assertTrue(all(not r["cleared"] and r["post"][2] == [53] for r in refs))
        self.assertNotIn(["observations", "ended"], [r["position"] for r in refs])

    def test_flag_71_is_still_active_and_conflicts_are_retained(self):
        refs = self.rows[807]["observed_returns"]
        self.assertEqual(Counter(r["source"] for r in refs), {
            audit.flag.exceptions.NAME: 14, audit.flag.NAME: 3, audit.masks.NAME: 1})
        self.assertEqual([r["position"] for r in refs if r["source"] == audit.masks.NAME],
                         [["witnesses", 10, "trace"]])
        self.assertEqual(Counter(tuple(r["conflict"]) for r in refs),
                         {(): 9, (122,): 3, (123,): 3, (122, 123): 3})
        self.assertEqual(self.doc["summary"]["conflicts"], 9)
        for r in refs:
            self.assertIn(71, r["post"][1])
            self.assertEqual(r["post"][2], [4, 69, 70, 122, 123])
        self.assertEqual([r["cleared"] for r in refs if r["source"] == audit.flag.NAME],
                         [[9, 10, 11, 12, 5]]*3)

    def test_service_guard_and_transfer_are_separate(self):
        self.assertEqual({i: [c["position"][1] for c in r["controls"]
                              if c["source"] == audit.service.NAME]
                          for i, r in self.rows.items() if any(c["source"] == audit.service.NAME
                                                              for c in r["controls"])},
                         {575: [28], 818: [34], 1025: [46], 1053: [51]})
        self.assertEqual([c["position"] for c in self.rows[1025]["controls"]
                          if c["kind"] == audit.checks.TRANSFER],
                         [["observations", 2, j] for j in range(6)])
        self.assertTrue(all(c["kind"] == audit.service.RANDOM for c in self.rows[818]["controls"]))
        for i in (1011, 1018):
            self.assertEqual([c["kind"] for c in self.rows[i]["controls"]],
                             ["decline", "early_write_guard", "decline"])
        self.assertTrue(all("post" not in c for r in self.rows.values() for c in r["controls"]))

    def test_unrelated_same_number_sections_and_incomplete_calls_are_rejected(self):
        source = audit.flag
        raw = audit._load(source.NAME, source.BLOB)["routes"]["normal"]["rows"][2]
        for change in ("missing_post", "different_section", "swapped_flags", "service", "finished_71"):
            row = deepcopy(raw)
            if change == "missing_post":
                del row["post"]
            elif change == "different_section":
                row["selected"][-1] = [0, 1]
            elif change == "swapped_flags":
                ops = row["changes"][0][1]
                ops[-2:] = reversed(ops[-2:])
            elif change == "service":
                row["stop"] = audit.service.RANDOM
            else:
                row["post"][2].append(71)
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._returned(deepcopy(self.rows[807]), source, ["routes", "normal", "rows", 2], row)
