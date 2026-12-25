"""Public owner matching and synthetic boundary checks."""
from copy import deepcopy
import json
import unittest

from tools import stoneage_quest_request_warp_owners as owners


class WarpOwnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs, cls.rows = owners._data()
        cls.report = owners.source_scope()

    def test_full_denominator_and_partial_parameter_check(self):
        self.assertEqual(json.loads(json.dumps(self.report)), self.report)
        self.assertEqual(self.report["summary"], dict(
            owners=202, create_files=42, scripts=188, shared_scripts=10, floors=109,
            matching_ordinals=201, ordinal_drift=1, raw_braces=1669, parsed_blocks=1668,
            early_brace_ends=7, explicit_zero_time=185, missing_time=17, repeated_identical_cap=4,
            parameter_files=5, geometry=dict(corner_only=181, short_center=18, unit_center_only=1,
                                            corner_and_center=2)))
        self.assertFalse(any(self.report["limits"].values()))
        self.assertEqual(self.report["owners_sha256"], "f0428057638223f1b27597218fdcbd147a0c98ec714b913785ebed57b5fc8dd7")

    def test_single_shop_exception_preserves_neighbor(self):
        self.assertEqual(self.report["ordinal_changes"], [[owners.SHOP, 16, 15]])
        index, joined, _, _ = owners._join(self.refs, self.rows)
        self.assertEqual(index[owners.SHOP, 16][11], "npcgen_signboard")
        self.assertEqual(joined[owners.SHOP, 15][0]["original_source_script_path"], "genout/wpm_1020_18_12")
        for (path, ordinal), (ref, _) in joined.items():
            if path != owners.SHOP:
                self.assertEqual(ordinal, ref["source_create_brace_ordinal"])

    def test_focus_coordinates_and_ownership(self):
        self.assertEqual([(r["key"], r["source"]) for r in self.report["focus"]], [
            (["king/event69_alpha.create", 6], [40, 10, 9]),
            (["genout/manmoshall.create", 18], [117, 6, 5]),
            (["genout/40npc.create", 0], [40, 1, 8]),
            (["genout/40npc.create", 1], [40, 13, 1]),
            (["genout/40npc.create", 2], [40, 12, 18])])
        for site in self.report["focus"]:
            self.assertEqual((site["script_owners"], site["coordinate_owners"]), (1, 1))

    def test_reordered_references_keep_the_same_join(self):
        self.assertEqual(self.report, owners._scope(list(reversed(self.refs)), self.rows))

    def test_stale_ordinal_or_broken_reference_fails_closed(self):
        for key, value in (("source_create_brace_ordinal", 15), ("floor_id", 40),
                           ("original_source_script_sha256", "0" * 64), ("source_borncenter_numbers", [18, 12])):
            changed = deepcopy(self.refs)
            shop, = [r for r in changed if r["source_create_path"] == owners.SHOP]
            shop[key] = value
            with self.assertRaises(ValueError):
                owners._scope(changed, self.rows)
        with self.assertRaises(ValueError):
            owners._scope(self.refs[:-1], self.rows)

    def test_duplicate_focus_cell_is_not_unique(self):
        rows = deepcopy(self.rows)
        row, = [r for r in rows if r[5] == 40 and r[11] == "npcgen_warp"]
        row[7] = [10, 9, 10, 9]
        with self.assertRaisesRegex(ValueError, "coordinate conflict"):
            owners._scope(self.refs, rows)

    def test_embedded_brace_byte_does_not_cut_the_record(self):
        first = b"{\nkey=value}extra\nnumber=5\n}\n"
        second = b"{\nnumber=9\n}"
        raw = b"header\n" + first + second
        spans = list(owners._spans(raw))
        self.assertEqual([raw[a:b] for a, b in spans], [first, second])

    def test_ambiguous_caps_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "ambiguous fields"):
            owners._fields([(b"createnum", b"1"), (b"createnum", b"2")], {}, [])


if __name__ == "__main__":
    unittest.main()
