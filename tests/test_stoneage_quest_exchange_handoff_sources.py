import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_handoff_sources as src


class HandoffSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = src.cases()
        cls.report = src.source_report()
        cls.sections = cls.report["sections"]

    def test_legacy_cases_are_unobserved_in_the_site_receipt(self):
        expected = [("giiru/event/garunaev3", 0), ("giiru/event/garunaev6", 0),
                    ("jaruga/event/20501ev2", 1), ("jaruga/event/event01_2", 2),
                    ("sainasu/event/nevent02_3", 0)]
        self.assertIsInstance(self.cases, tuple)
        self.assertEqual([(c.path, c.ordinal) for c in self.cases], expected)
        self.assertEqual([(s["path"], s["ordinal"]) for s in self.sections], expected)
        text = json.dumps(self.report)
        self.assertEqual(json.loads(text), self.report)
        self.assertFalse(any(self.report["limits"].values()))
        for c, s in zip(self.cases, self.sections, strict=True):
            self.assertIsInstance(c, src.Case)
            self.assertNotIn(c.condition, text)
            self.assertNotIn(c.args, text)
            self.assertEqual(c.section_sha, s["section_sha256"])
            self.assertRegex(s["script_sha256"], "^[0-9a-f]{64}$")
            self.assertEqual([list(k.key) for k in c.sites], [k["key"] for k in s["sites"]])

    def test_held_items_are_not_debits(self):
        self.assertEqual([s["predicate_order"] for s in self.sections],
                         [[2503, 2504, 2414]] * 2 + [[2463], [1983, 1982], [2449]])
        self.assertEqual([s["condition_only"] for s in self.sections], [[2414], [2414], [], [1982], []])
        self.assertEqual([s["level_gt"] for s in self.sections], [None, None, None, 0, 0])
        self.assertEqual([s["debit"] for s in self.sections],
                         [[[2503, 1], [2504, 1]]] * 2 + [[[2463, 1]], [[1983, 1]], [[2449, 1]]])
        self.assertEqual([s["credit"] for s in self.sections],
                         [[2506, 1], [2506, 1], [2464, 1], [1984, 1], [1264, 1]])
        self.assertEqual([s["source_credit_quantity"] for s in self.sections], [None, None, 1, None, None])

    def test_context_does_not_treat_type_count_as_event_count(self):
        contexts = [s["context"] for s in self.sections]
        self.assertEqual([c["type_sections"] for c in contexts], [13, 15, 2, 4, 2])
        self.assertEqual([c["missing_event_numbers"] for c in contexts], [[], [3], [], [], []])
        self.assertEqual([c["earlier_message_items"] for c in contexts],
                         [[], [], [[2464]], [[2401], [1984]], []])
        self.assertEqual([c["later_flag_writes"] for c in contexts], [[4], [6], [], [], []])
        self.assertEqual([c["later_grants"] for c in contexts], [[], [4], [], [3], []])

    def test_matching_image_is_not_matching_item(self):
        rows = {r["id"]: r for r in self.report["item_rows"]}
        self.assertEqual({n for n, r in rows.items() if r["role"] == "target"},
                         {1264, 1982, 1983, 1984, 2414, 2449, 2463, 2464, 2503, 2504, 2506})
        self.assertEqual(rows[2446]["role"], "upstream_input")
        self.assertEqual(rows[2401]["role"], "earlier_message")
        self.assertEqual(rows[2463]["image"], rows[2464]["image"])
        self.assertNotEqual(rows[2463]["sha256"], rows[2464]["sha256"])
        shard = json.loads(src.read_item(src.SHARD))
        by_id = {r[0]: r for r in shard["rows"]}
        by_id[2463][1] = by_id[2464][1]
        with patch.object(src, "read_item", return_value=json.dumps(shard)):
            with self.assertRaisesRegex(ValueError, "configured item identity"):
                src.source_report()

    def test_six_fixed_configurations(self):
        sites = [s for section in self.sections for s in section["sites"]]
        self.assertEqual([(s["floor"], s["x"], s["y"], s["graphic"]) for s in sites], [
            (31205, 12, 11, 100250), (31205, 12, 12, 100252), (20507, 32, 29, 16207),
            (20105, 16, 20, 16024), (3305, 15, 14, 16016), (3105, 12, 18, 16017)])
        for site in sites:
            self.assertEqual((site["direction"], site["population_cap"], site["time"]), (6, 1, 0))
            self.assertRegex(site["block_sha256"], "^[0-9a-f]{64}$")
            self.assertRegex(site["file_sha256"], "^[0-9a-f]{64}$")

    def test_same_floor_handoff_cannot_use_the_other_town(self):
        prior = self.report["upstream"]
        self.assertEqual(prior["observed_counts"], [10, 11, 12, 13, 14, 15])
        self.assertEqual((prior["input_id"], prior["observed_credit"]), (2446, [2449, 1]))
        pairs = self.report["q28_pairs"]
        self.assertEqual([(r["floor"], r["upstream_key"][1], r["downstream_key"][1],
                           r["upstream_xy"], r["downstream_xy"]) for r in pairs],
                         [(3305, 1, 0, [12, 14], [15, 14]), (3105, 3, 2, [14, 15], [12, 18])])
        a, b = prior["sites"]
        dest = self.sections[-1]["sites"]
        self.assertEqual(src._pairs([b, a], dest), pairs)
        with self.assertRaisesRegex(ValueError, "Q28 CREATE pair"):
            src._pairs([dict(a, floor=b["floor"]), dict(b, floor=a["floor"])], dest)
        with self.assertRaisesRegex(ValueError, "same-floor coverage"):
            src._pairs([a, a], dest)

    def test_reject_unrecorded_window_or_altered_omission(self):
        receipt = src._load(src.SITE_RECEIPT, src.SITE_BLOB)
        row = next(r for r in receipt["matrix"]["rows"] if r["path"] == src.DOWNSTREAM and not r["ordinal"])
        row["windows"] = 1
        with self.assertRaisesRegex(ValueError, "legacy fixture identity"):
            src._select(receipt, src.audit()[1])
        blocks = [b for b in src.frozen_catalogue()["source_event_blocks"] if b["script_path"] == src.DOWNSTREAM]
        inputs = src._load(src.BOUNDARIES)["inputs"]
        file = next(f for f in inputs["files"] if f["sha256"] == blocks[0]["source_file_sha"])
        file["sections"][0]["GetItem"] = [[1264, 1]]
        with self.assertRaisesRegex(ValueError, "source operands"):
            src._section(self.cases[-1], blocks, file["sections"][0])


if __name__ == "__main__":
    unittest.main()
