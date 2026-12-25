from collections import Counter
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_index as idx


class RequestIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = idx.request_index()
        cls.groups = {g["event_number"]: g for g in cls.report["groups"]}
        cls.pairs = {p["event_number"]: p for p in cls.report["pairs"]}
        cls.flags = {f["flag"]: f for f in cls.report["flag_references"]}

    def test_complete_request_scope_and_negative_number(self):
        r = self.report
        text = json.dumps(r)
        self.assertEqual(json.loads(text), r)
        self.assertFalse(any(r["limits"].values()))
        self.assertNotIn("condition_literal", text)
        self.assertNotIn("NOWEV=", text)
        all_rows = r["requests"]
        self.assertEqual(len(all_rows), 81)
        self.assertEqual(len({s["path"] for s in all_rows}), 59)
        self.assertEqual(len({(s["path"], s["ordinal"]) for s in all_rows}), 81)
        self.assertEqual(sum(s["event_number"] == -1 for s in all_rows), 23)
        self.assertTrue(all(s["event_number"] is not None for s in all_rows))
        self.assertEqual(sum(s["event_number"] >= 0 for s in all_rows), 58)
        self.assertEqual([(s["path"], s["ordinal"], s["type"]) for s in r["missing_event_numbers"]],
                         [("giiru/event/garunaev6", 3, "MESSAGE")])
        for s in all_rows:
            for k in ("section_sha256", "script_sha256", "condition_sha256"):
                self.assertRegex(s[k], "^[0-9a-f]{64}$")

    def test_collisions_are_not_unique_pairs(self):
        self.assertEqual(len(self.groups), 52)
        self.assertNotIn(-1, self.groups)
        self.assertEqual(Counter(g["status"] for g in self.groups.values()),
                         {"one_each": 28, "multiple": 13, "no_same_number_accept": 11})
        self.assertEqual(self.report["summary"]["repeated_request_numbers"], [2, 10, 11, 31, 46])
        self.assertEqual(len(self.groups[28]["accept_keys"]), 70)
        self.assertEqual(len(self.groups[46]["request_keys"]), 3)
        self.assertEqual(sum(len(g["accept_keys"]) for g in self.groups.values()), 134)
        self.assertEqual({n for n, g in self.groups.items() if g["status"] == "one_each"}, self.pairs.keys())
        self.assertTrue(all(p["same_number_end_flag"] for p in self.pairs.values()))
        self.assertEqual([k for k in self.groups if not self.groups[k]["accept_keys"]],
                         [29, 30, 37, 54, 66, 67, 68, 69, 70, 72, 173])

    def test_other_event_can_write_the_flag(self):
        self.assertFalse(self.groups[37]["accept_keys"])
        setter, = self.groups[37]["other_flag_writers"]
        self.assertEqual((setter["event_number"], setter["type"]), (38, "REQUEST"))
        self.assertEqual(self.pairs[38]["request_flag_tests"], [[["NOWEV", "=", 37]]])
        self.assertEqual(self.pairs[38]["accept_flag_tests"], [[["ENDEV", "=", 37]]])
        self.assertEqual(self.pairs[38]["request"]["end_flags"], [37])
        self.assertEqual(self.pairs[38]["accept"]["end_flags"], [38])
        self.assertEqual(self.report["summary"]["no_end_flag_writer"], [173])
        self.assertEqual([self.groups[i]["other_flag_writers"][0]["event_number"] for i in (66, 67, 68)],
                         [55, 56, 57])
        self.assertEqual(self.flags[12]["request_keys"], [])
        self.assertEqual(self.flags[12]["accept_keys"], [["sainasu/event/event12", 0]])
        self.assertEqual(self.flags[12]["end_flag_writers"], [])
        self.assertEqual(self.flags[12]["references"], [
            dict(event_number=9, side="accept", branch=1, field="ENDEV", op="=")])

    def test_source_groups_keep_negative_tests_and_unresolved_conditions(self):
        self.assertEqual(self.report["summary"]["requests_with_conditions"], 65)
        self.assertEqual(sum(p["both_conditions"] for p in self.pairs.values()), 20)
        self.assertEqual(self.pairs[25]["request_flag_tests"], [
            [["ENDEV", "!=", 26], ["ENDEV", "=", 23]], [["ENDEV", "!=", 26], ["ENDEV", "=", 24]]])
        self.assertEqual(self.pairs[64]["request_flag_tests"], [[["ENDEV", "=", 63]]])
        self.assertEqual(self.pairs[65]["request_flag_tests"], [[["NOWEV", "=", 64]]])
        self.assertFalse(self.pairs[65]["request"]["closed"])
        self.assertIsNone(self.pairs[41]["request_flag_tests"])
        self.assertEqual(self.pairs[41]["accept_flag_tests"],
                         [[["NOWEV", "=", 41], ["ENDEV", "=", 4], ["NOWEV", "=", 42]]])
        extra = [s for s in self.report["requests"] if s["event_number"] == 2]
        self.assertEqual([[g[1][:3] for g in s["conditions"]] for s in extra],
                         [[["SP", "=", 1], ["SP", "=", 2]], [["SP", "=", 0], ["SP", "=", 3]]])

    def test_batches_partition_candidates_without_assuming_transfer(self):
        batches = self.report["batches"]
        self.assertEqual(Counter(n for batch in batches.values() for n in batch), Counter(self.pairs.keys()))
        self.assertEqual(batches["direct_item_candidates"], [3, 5])
        self.assertEqual(batches["shared_item_extra_conditions"], [8, 39])
        self.assertEqual(batches["shared_item_missing_detail"], [44, 45])
        self.assertEqual(batches["shared_item_completion_gates"], [32, 33, 34])
        self.assertEqual(self.report["summary"]["shared_item_numbers"], [3, 5, 8, 32, 33, 34, 39, 44, 45])
        self.assertEqual(self.pairs[8]["request_flag_tests"], [[["ENDEV", "=", 7]]])
        self.assertEqual(self.pairs[8]["additional_accept_item_refs"], [2414])
        self.assertEqual(self.pairs[39]["additional_accept_item_refs"], [2698])
        self.assertEqual(self.pairs[13]["debit_only"], [2431])
        self.assertEqual(self.pairs[23]["predicate_only"], [2414])
        self.assertEqual([self.pairs[n]["shared_items"] for n in (32, 33, 34)], [[2603]] * 3)
        self.assertEqual(self.pairs[34]["request_flag_tests"],
                         [[["ENDEV", "=", 4], ["ENDEV", "=", 33], ["ENDEV", "=", 32]]])

    def test_3_and_5_have_distinct_anchors_and_omitted_amounts(self):
        focus = self.report["focus"]
        self.assertEqual([(s["event_number"], s["type"], s["ordinal"], s["floor"]) for s in focus["order"]],
                         [(3, "REQUEST", 1, 1400), (3, "ACCEPT", 0, 1300),
                          (5, "REQUEST", 1, 1300), (5, "ACCEPT", 0, 1400)])
        self.assertEqual([s["commands"] for s in focus["order"]], [
            {"GetItem": [2416]}, {"DelItem": [2416], "EndSetFlg": [3]},
            {"GetItem": [2423]}, {"DelItem": [2423], "GetItem": [2448], "EndSetFlg": [5]}])
        self.assertTrue(focus["quantities_omitted"])
        self.assertEqual(self.pairs[3]["request"]["conditions"], [[["LV", ">", 0, None, None]]])
        self.assertEqual(self.pairs[5]["request_flag_tests"], [[["ENDEV", "=", 3]]])
        self.assertEqual(self.pairs[5]["accept_flag_tests"], [[["NOWEV", "=", 5]]])
        self.assertEqual(focus["adjacent_message"]["conditions"],
                         [[["ENDEV", "=", 3, None, None]], [["ENDEV", "=", 5, None, None]]])
        self.assertEqual([(s["id"], s["line"]) for s in focus["items"]], [(2416, 1999), (2423, 2006), (2448, 2031)])

    def test_reject_wrong_identity_even_if_path_and_event_still_match(self):
        cat = idx.frozen_catalogue()
        block = next(b for b in cat["source_event_blocks"] if idx._key(b) == ("sainasu/event/event03_1", 1))
        block["source_file_sha"] = "0" * 64
        with patch.object(idx, "frozen_catalogue", return_value=cat):
            with self.assertRaisesRegex(ValueError, "catalogue identities"):
                idx.request_index()
        with self.assertRaisesRegex(ValueError, "condition does not belong"):
            idx._section(block, {idx._key(block): ("27", "ENDEV=5")})
        with self.assertRaisesRegex(ValueError, "candidate number identity"):
            idx._pair(self.pairs[3]["request"], self.pairs[5]["accept"])


if __name__ == "__main__":
    unittest.main()
