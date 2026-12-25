"""Public checks for the traced PC deletion boundary and isolated controls."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_debit as debit
from tools import stoneage_quest_exchange_debit_probe as probe
from tools.stoneage_quest_exchange_audit import ROOT, REC


class DebitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = debit.load_report()
        cls.source = debit.source_report()
        cls.sections = cls.receipt["sections"]

    def test_pinned_observations_and_scope(self):
        expected = (debit.serialize(self.receipt) + "\n").encode("ascii")
        self.assertEqual((ROOT / REC / debit.NAME).read_bytes(), expected)
        summary = debit.verify(self.receipt)
        self.assertEqual([summary[k] for k in ("sections", "window_groups", "standalone", "new_replays")],
                         [21, 105, 216, 0])
        self.assertEqual(summary["by_mode"]["original"],
                         dict(flag_one=0, numeric_conversions=48, slot_reads=0, id_reads=0,
                              cleared=0, requested=38, inserted=35, complete=18))
        self.assertFalse(any(self.receipt["limits"].values()))

    def test_equal_length_control_and_absent_quantity(self):
        summary = self.receipt["summary"]["by_mode"]
        self.assertEqual(summary["neutral"], summary["original"])
        self.assertEqual(summary["break_zero"], summary["break_one"])
        self.assertEqual(summary["break_one"]["flag_one"], 21)
        self.assertEqual(summary["omitted"]["flag_one"], 0)
        for mode in ("omitted", "break_zero", "break_one"):
            self.assertEqual((summary[mode]["cleared"], summary[mode]["inserted"]), (113, 44))
        self.assertEqual((summary["omitted"]["slot_reads"], summary["break_one"]["slot_reads"]), (480, 241))
        ref = dict(zip(debit.COLUMNS, self.receipt["reference"], strict=True))
        self.assertEqual((ref["flag"], ref["slot_reads"], ref["cleared"]), (0, 20, list(range(5, 16))))
        self.assertEqual((ref["requested"], ref["inserted"]), ([2449], [5]))

    def test_one_field_in_one_block(self):
        item = dict(ordinal=1, DelItem=[[2590, 2], [2591, 1]])
        left = b"DelItem:2590*2,2591*1|EventEnd"
        original = left * 3
        self.assertEqual(probe.parameters(original, item, "original"), original)
        self.assertEqual(probe.parameters(original, item, "omitted"),
                         left + b"DelItem:2590,2591|EventEnd" + left)
        for mode, value in (("neutral", b"Spare:1|"), ("break_zero", b"Break:0|"), ("break_one", b"Break:1|")):
            self.assertEqual(probe.parameters(original, item, mode), left + value + left + left)
        for bad in (b"Break:0|" + original, original.replace(b"2590*2", b"2590*1"),
                    original.replace(b"DelItem:", b"DelItem:1|DelItem:")):
            with self.assertRaises(ValueError):
                probe.parameters(bad, item, "omitted")
        with self.assertRaises(ValueError):
            probe.parameters(original, item, "unsupported")

    def test_direct_scan_surplus_and_held_only(self):
        for source in self.source["sections"]:
            controls = debit._direct(source)
            expected = sum(q for _, q in source["DelItem"])
            extra = 5 + len(source["ids"])
            for name in ("source-0", "extra-0", "packed-0", "mixed-0"):
                row = controls[name]
                self.assertEqual(row["result"], 1)
                self.assertEqual(row["numbers"], [v for pair in source["DelItem"] for v in pair])
                self.assertEqual((row["scan"], row["reads"], row["clear"]), ([], [], []))
            self.assertEqual(len(controls["source-1"]["clear"]), expected)
            self.assertIn(extra, controls["extra-1"]["remaining"])
            self.assertIn(0, controls["mixed-1"]["clear"])
            self.assertEqual(controls["omitted-1"]["clear"], controls["omitted-0"]["clear"])
            self.assertIn(extra, controls["omitted-0"]["clear"])
            self.assertEqual(controls["source-1"]["remaining"],
                             [n for n, item in enumerate(source["ids"], 5) if item in source["condition_only"]])
            self.assertTrue(all(field == 0 for row in controls.values() for _, field in row["reads"]))

    def test_one_handle_is_not_four_clears_and_mixed_operands_are_independent(self):
        rows = {tuple(map(tuple, s["DelItem"])): s for s in self.source["sections"]}
        count = debit._direct(rows[((2590, 4),)])
        self.assertEqual(count["packed-1"]["clear"], [19])
        self.assertEqual(count["packed-1"]["result"], 1)
        self.assertEqual(count["source-1"]["clear"], [5, 6, 7, 8])
        mixed = debit._direct(rows[((2590, 2), (2591, 1))])
        self.assertEqual(mixed["source-1"]["clear"], [6, 7, 5])
        self.assertEqual(mixed["omit-only-0"]["clear"], [6, 7, 8])
        self.assertEqual(mixed["omit-only-1"]["clear"], [5])

    def test_reopen_is_not_another_grant(self):
        changed = [(v["path"], v["reopen"]) for v in self.sections
                   if v["reopen"][:2] != [v["ordinal"], v["branch"]]]
        self.assertEqual(changed, [
            ("jaruga/event/20501ev2", [0, 1, [0, 4, 231]]),
            ("jaruga/event/event01_2", [1, 1, [0, 4, 231]])])
        self.assertEqual(self.receipt["summary"]["same_selection_on_reopen"], 19)
        self.assertFalse(self.receipt["limits"]["second_confirmation"])

    def test_reject_mixed_or_changed_projections(self):
        with patch.object(debit, "source_report", return_value=self.source):
            for key, value in (("helper_sha256", "0" * 64), ("window_sha256", "0" * 64),
                               ("branch", True), ("reopen", [0, 1, [0, 12, 235]])):
                bad = deepcopy(self.receipt)
                bad["sections"][0][key] = value
                with self.assertRaises(ValueError):
                    debit.verify(bad)
            for change in ("promotion", "replacement", "drop", "implicit", "original"):
                bad = deepcopy(self.receipt)
                if change == "promotion":
                    bad["limits"]["promoted_sections"] = True
                elif change == "replacement":
                    bad["sections"][0] = bad["sections"][1]
                elif change == "drop":
                    bad["sections"].pop()
                elif change == "implicit":
                    bad["reference"][3] = 0
                else:
                    rows = bad["sections"][0]["effects"]
                    rows[0] = ["original"] + rows[2][1:]
                with self.assertRaises(ValueError):
                    debit.verify(bad)

    def test_private_input_must_match_before_analysis(self):
        with TemporaryDirectory() as tmp, patch.object(probe, "symbols") as disassembly:
            (Path(tmp) / "gmsv.exe").write_bytes(b"unverified")
            with self.assertRaisesRegex(ValueError, "identity"):
                probe.load(tmp, self.source)
            disassembly.assert_not_called()


if __name__ == "__main__":
    unittest.main()
