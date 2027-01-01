from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_station_transfer_inputs as audit


class TransferInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _, _ = audit.targets()

    def test_inputs_and_previous_status(self):
        rows = [r for r, *_ in self.rows.values()]
        self.assertEqual(len(rows), 69)
        self.assertEqual(len({r["script"] for r in rows}), 10)
        self.assertEqual(len({r["catalogue_index"] for r in rows}), 45)
        self.assertEqual(Counter(t[-1] for t in self.rows.values()),
                         dict(stopped=5,comparison_only=3,opening_only=61))
        self.assertEqual([i for i,t in self.rows.items() if t[-1] == "stopped"], [73,94,104,115,126])
        self.assertEqual([i for i,t in self.rows.items() if t[-1] == "comparison_only"], [266,316,317])

    def test_no_extra_items_or_flags_from_earlier_examples(self):
        self.assertEqual(self.rows[266][0]["before"], [[],[39],[],1,20])
        self.assertEqual(self.rows[316][0]["before"], [[[5,18551]],[65],[],1,20])
        self.assertEqual(self.rows[317][0]["before"], [[],[65],[],1,20])
        self.assertEqual(self.rows[328][0]["before"][0], [[5,18539],[6,12667]])

    def test_separate_group_inputs_for_same_source_section(self):
        refs = [self.rows[i][0] for i in range(94,101)]
        self.assertEqual(len({r["catalogue_index"] for r in refs}),1)
        self.assertEqual([r["group"] for r in refs], list(range(1,8)))
        self.assertEqual([r["before"][0][0][1] for r in refs], [2710,2711,2714,2715,2716,2717,2718])
        self.assertTrue(all(r["declared_items"] == [2708] for r in refs))

    def test_missing_stop_or_invented_final_bag_rejected(self):
        ref = self.rows[94][0]
        result = dict(stop=audit.SERVICE, selected=[[3,1],[3,1]], cleared=[5], inserted=[5], requested=[2708],
                      headers=[[0,12,235],[0,1,430]], replies=[4,1], decline=True,
                      calls=[["remove"],["create"],["insert"]])
        before = deepcopy(result)
        self.assertNotIn("post", audit._prefix(result,ref,None))
        self.assertEqual(before,result)
        for patch in (dict(post=[]),dict(stop="return"),dict(cleared=[6]),dict(cleared=[5,5]),
                      dict(selected=[[3,1],[3,2]]),dict(decline=False),dict(requested=[2710])):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._prefix(dict(result,**patch),ref,None)
