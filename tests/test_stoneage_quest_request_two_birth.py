from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from tools import stoneage_quest_request_two_birth as birth


class CreationDraft(unittest.TestCase):
    def test_draft_uses_zero_based_origin_and_four_distinct_flags(self):
        result = birth.report()
        self.assertFalse(any(result["limits"].values()))
        self.assertEqual(result["inputs"], 192)
        self.assertEqual(result["setup"]["GOLD"], 10000000)
        for i, row in enumerate(result["drafts"]):
            self.assertEqual((row["level"], row["gold"], row["field17"]), (1, 1000000, 60))
            self.assertEqual((row["birth"], row["elder"], row["field30"]), (i+1, i, 1 << i))
            self.assertEqual(row["bits"], [int(i == j) for j in range(4)])
            self.assertEqual(row["start"], list(birth.home.STARTS[i]))

    def test_distinguish_controls_and_actor_values(self):
        rows = [[*d["start"], d["level"], d["gold"], d["field17"], d["field30"], d["elder"], d["bits"]]
                for d in birth.report()["drafts"]]
        for index, value in ((0, 2006), (3, True), (4, 99), (4, 10000000), (5, 20),
                             (6, None), (6, True), (6, 0), (6, 9), (7, 1), (8, [0, 1, 0, 0])):
            with self.subTest(i=index, value=value), self.assertRaises(ValueError):
                bad = deepcopy(rows)
                bad[0][index] = value
                birth._check(bad)

    def test_blanks_and_untrusted_inputs(self):
        keys = [b"ITEM1", b"ITEM2"]
        self.assertEqual(birth._values(b"Item1=0 # c\nITEM2=\n", keys), {keys[0]: 0, keys[1]: None})
        for raw in (b"ITEM1=1", b"ITEM1=1\nitem1=2\nITEM2=", b"ITEM1=one\nITEM2=0"):
            with self.assertRaises(ValueError):
                birth._values(raw, keys)
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "gmsv.exe").write_bytes(b"foreign")
            with self.assertRaisesRegex(ValueError, "identity"):
                birth.report(td)
