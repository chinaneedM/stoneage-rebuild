from collections import Counter
import json
import unittest

from tools import stoneage_quest_exchange_remaining_sources as src
from tools.stoneage_quest_exchange_audit import REC, ROOT, git_blob
from tools.stoneage_quest_exchange_handoff import NAME


class RemainingSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = src.source_report()
        cls.sections = {src._key(r): r for r in cls.report["sections"]}

    def test_exact_overlay_and_coverage(self):
        r = self.report
        self.assertEqual(json.loads(json.dumps(r)), r)
        self.assertFalse(any(r["limits"].values()))
        self.assertEqual(r["prior_blob"], git_blob((ROOT / REC / NAME).read_bytes()))
        self.assertEqual(r["site_blob"], src.load_report()["sources"]["prior_blob"])
        old = src._load(src.SITE_RECEIPT, src.SITE_BLOB)["matrix"]["rows"]
        missing = {src._key(s) for s in old if s["decision"] == "no_window_evidence"}
        self.assertEqual(list(self.sections), sorted(missing - set(src.TARGETS)))
        self.assertEqual(len(self.sections), 24)
        self.assertEqual(Counter(s["prior"] for s in self.sections.values()),
                         {"mixed_alternatives": 1, "implicit_or_complex_deletion": 2, "missing_detail": 21})
        self.assertEqual(len(self.report["other_sections"]), 16)
        self.assertFalse(self.sections.keys() & {src._key(r) for r in self.report["other_sections"]})
        self.assertEqual(r["summary"]["other_types"], {"ACCEPT": 4, "MESSAGE": 12})
        self.assertEqual((r["summary"]["scripts"], r["summary"]["type_sections"]), (15, 40))
        for row in self.sections.values():
            for field in ("script_sha256", "section_sha256", "condition_sha256"):
                self.assertRegex(row[field], "^[0-9a-f]{64}$")
            self.assertEqual(row["unparsed_lines"], 0)

    def test_previous_section_cannot_be_replaced_by_neighbour(self):
        old = src._load(src.SITE_RECEIPT, src.SITE_BLOB)
        later = src.load_report()
        later["summary"]["overlay"]["changes"][-1]["sites"][0][1] = 1
        with self.assertRaisesRegex(ValueError, "handoff section identity"):
            src._pending(old, later)
        later = src.load_report()
        later["summary"]["overlay"]["changes"][0]["ordinal"] = 1
        with self.assertRaisesRegex(ValueError, "handoff section set"):
            src._pending(old, later)

    def test_poru_has_bindings_but_no_fixed_borncorner(self):
        self.assertEqual({k for k, r in self.sections.items() if not r["sites"]},
                         {("poru/mary12", 0), ("poru/mary12", 1), ("poru/boy05", 0)})
        for p, i, raw, floor, xy in (("poru/mary12", 15, 16, 5541, [44, 7]),
                                     ("poru/boy05", 24, 24, 500, [172, 358])):
            ref = self.sections[p, 0]["center_only"]
            self.assertEqual((ref["key"][1], ref["raw_brace_ordinal"], ref["floor"]), (i, raw, floor))
            self.assertEqual(ref["borncenter"], xy + [1, 1])
            self.assertIsNone(ref["time"])
            self.assertNotIn("x", ref)
        self.assertEqual(self.sections["poru/mary12", 0]["center_only"],
                         self.sections["poru/mary12", 1]["center_only"])
        self.assertEqual([self.sections["poru/mary12", i]["GetItem"] for i in (0, 1)],
                         [[[18558, 2]], [[18558, 1]]])
        boy = self.sections["poru/boy05", 0]
        self.assertEqual(boy["predicate_ITEM"], [[i, 2247 + i, None, False] for i in range(1, 7)])
        self.assertEqual(boy["DelItem"], [[i, None] for i in range(2248, 2254)])
        self.assertEqual(boy["GetItem"], [[2414, None]])

    def test_fixed_configurations_include_each_creation_block(self):
        sites = [s for row in self.sections.values() for s in row["sites"]]
        self.assertEqual((len(sites), len({tuple(s["key"]) for s in sites}), len({s["floor"] for s in sites})),
                         (25, 15, 12))
        for site in sites:
            self.assertEqual((site["time"], site["population_cap"]), (0, 1))
        two = self.sections["sainasu/event/10900_1", 1]
        self.assertEqual([(s["floor"], s["x"], s["y"]) for s in two["sites"]],
                         [(10920, 66, 57), (10920, 63, 57)])
        self.assertEqual(two["predicate_ITEM"], [[1, 2479, None, True], [1, 2480, None, False]])
        self.assertEqual(self.sections["jaruga/event/20700_1", 1]["predicate_ITEM"],
                         [[1, 2480, None, True], [1, 2479, None, False]])

    def test_extra_fields_and_identical_condition_hashes_are_preserved(self):
        summary = self.report["summary"]
        self.assertEqual(summary["extra_fields"], {"DelStone": 4, "KeyWord": 3})
        self.assertEqual(summary["extra_condition_keys"], {"DR": 5})
        group = [self.sections[src.SINK, i] for i in (1, 2, 3)]
        self.assertEqual(len({r["condition_sha256"] for r in group}), 1)
        self.assertEqual(len({r["section_sha256"] for r in group}), 3)
        self.assertEqual([r["GetItem"] for r in group], [[[2709, None]], [[2710, None]], [[2711, None]]])
        for r in group:
            self.assertEqual(r["extra_fields"], ["KeyWord"])
            self.assertEqual([v[3] for v in r["predicate_ITEM"]], [False] + [True] * 10)
        self.assertEqual(self.sections["chatroom/ticket1000", 2]["extra_fields"], ["DelStone"])
        self.assertEqual(self.sections["chatroom/ticket1000", 0]["extra_condition_keys"], ["DR"])
        self.assertNotIn(("chatroom/ticket110", 2), self.sections)

    def test_source_order_and_absent_quantities(self):
        self.assertEqual(self.report["summary"]["operand_counts"],
                         {"DelItem": 128, "GetItem": 30, "predicate_ITEM": 48})
        row = self.sections["sainasu/event/nevent01_1", 0]
        self.assertEqual(row["DelItem"], [[2434, 1]])
        self.assertEqual(row["GetItem"], [[2437, None], [11872, 2], [11863, None]])
        self.assertEqual([s["floor"] for s in row["sites"]], [2000, 4000])

    def test_high_numbered_rows_do_not_match_by_graphic(self):
        rows = {r["id"]: r for r in self.report["item_rows"]}
        self.assertEqual(Counter(r["shard"] for r in rows.values()), {"02": 36, "04": 4, "07": 3})
        self.assertEqual(rows[18561]["imagenumber"], rows[18562]["imagenumber"])
        self.assertNotEqual(rows[18561]["sha256"], rows[18562]["sha256"])
        inputs = src._load(src.BOUNDARIES)["inputs"]
        other = next(r for r in inputs["table"]["items"] if r["id"] == 18561)
        other["sha256"] = rows[18562]["sha256"]
        with self.assertRaisesRegex(ValueError, "configured item identity"):
            src._items(inputs, set(rows))


if __name__ == "__main__":
    unittest.main()
