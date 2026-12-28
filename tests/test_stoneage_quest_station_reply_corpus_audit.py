import unittest
from tools import stoneage_quest_station_reply_corpus_audit as audit


class CorpusTests(unittest.TestCase):
    def test_explicit_and_compact_positions_are_disjoint(self):
        doc = audit.report()
        s = doc["summary"]
        self.assertEqual((s["files"], s["reply_keys"]), (87, 1330))
        self.assertEqual(s["by_kind"], dict(populated=1174, empty=148, nonstandard=4, boolean=4))
        self.assertEqual((s["curated_explicit"], s["compact_matrix"], s["outside_explicit"]), (356, 69, 966))
        self.assertEqual((s["station_signature"], s["nonstation_signature"]), (253, 422))
        self.assertEqual((s["outside_populated"], s["outside_station_signature"],
                          s["outside_nonstation_signature"]), (846, 169, 249))
        self.assertEqual(doc["positions_sha256"], "a04a76ca20fbde0afb04122e7ab49f6029daa7b6bed667cf5cf123faa2f8b976")
        self.assertFalse(doc["establishes_reply"])
        self.assertEqual(len({(p["source"], tuple(p["position"])) for p in doc["positions"]}), 1330)

    def test_only_the_first_selection_and_header_count(self):
        row = dict(selected=[[0, 1]], headers=[[12, 235]], replies=[4], stop="return")
        self.assertTrue(audit._describe(row, set())[1])
        for change in (dict(selected=[[False, 1]]), dict(selected=[[2, 1], [0, 1]]),
                       dict(headers=[[12, 232], [12, 235]]), dict(replies=[]), dict(replies=False)):
            self.assertFalse(audit._describe(dict(row, **change), set())[1])
        with self.assertRaises(ValueError):
            audit._unique([("replies", []), ("replies", [4])])
        with self.assertRaises(ValueError):
            audit.inventory([], [])
