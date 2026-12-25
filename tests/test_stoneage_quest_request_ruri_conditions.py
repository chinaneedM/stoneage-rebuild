from copy import deepcopy
from dataclasses import replace
import unittest

from tools import stoneage_quest_request_ruri_conditions as c


class Event39Conditions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = c.report()
        cls.outer, _, cls.inner = [r["roles"] for r in cls.doc["candidates"]]

    def test_literal_threshold_needs_both(self):
        for level in (1, 63, 64, 65, 66):
            for end in ((), (39,), (4,), (4, 39)):
                self.assertEqual(c._match(self.outer, c.Start(end=end, level=level)),
                                 [1] if level > 64 and 4 in end else [])
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["literal_matches"]["retained_4"], [[], [], []])
        self.assertEqual(self.doc["literal_matches"]["accepted_without_level"], [[], [], [2]])

    def test_local_or_groups_do_not_select_or_charge(self):
        state = c.Start(ids=(2700,), end=(4,), now=(39,))
        self.assertEqual(c._match(self.inner, state), [1, 2])
        self.assertEqual(c._match(self.inner, replace(state, level=0)), [])
        self.assertEqual(c._match(self.inner, replace(state, now=(), end=(39,))), [1, 3])
        for invalid in (replace(state, level=True), replace(state, end=(39,))):
            with self.assertRaises(ValueError):
                c._match(self.inner, invalid)

    def test_unknown_operation_is_rejected(self):
        groups = deepcopy(self.outer)
        groups[0][0][1] = ">="
        with self.assertRaises(ValueError):
            c._match(groups, c.Start())

    def test_examine_entire_expression_and_disallow_coercion(self):
        for bad in (c.Start(end=(4.0,), level=65), c.Start(ids=(2700.0,)), c.Start(now=(39.0,)),
                    c.Start(now=(True,))):
            with self.assertRaises(ValueError):
                c._match(self.inner, bad)
        for bad in ([], [[]], [[[]]], [[["LV", ">", True, None, None]]]):
            with self.assertRaises(ValueError):
                c._match(bad, c.Start())
        groups = deepcopy(self.outer)
        groups[0][1][1] = "!="
        with self.assertRaises(ValueError):
            c._match(groups, c.Start(level=1))

    def test_config_drift(self):
        doc = c._load(c.access.WARP, c.access.WARP_PIN)
        scope = c._report("21")["conditional_warp"]
        npc = c.read(c.NPC)
        doc = deepcopy(doc)
        row = next(r for r in doc["source_control_segments"] if r["script_path"] == "genout/wpm_200_359_671")
        row["original_FREE_decoded_cp950_utf8_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            c._rows(doc, scope, npc, None)
        with self.assertRaises(ValueError):
            c._rows(c._load(c.access.WARP, c.access.WARP_PIN), dict(scope, actual_admission_or_fee_verified=True),
                    npc, None)


if __name__ == "__main__":
    unittest.main()
