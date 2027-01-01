from collections import Counter
import unittest

from tools import stoneage_quest_station_long_messages as messages


class LongMessageInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases=messages.targets()
        cls.rows=messages.previous.collect()[1]

    def test_shared_actors_keep_all_condition_addresses(self):
        positions = [i for ref,_,_ in self.cases.values() for i in ref["positions"]]
        self.assertEqual(len(self.cases),722)
        self.assertEqual(sorted(positions),list(range(786)))
        self.assertEqual(Counter(r["status"] for r in self.rows),{"selected":471,"redirected":315})
        self.assertEqual(sum(len(r["positions"])-1 for r,_,_ in self.cases.values()),64)

    def test_selected_group_may_differ_from_intended_group(self):
        for ref,_,raw in self.cases.values():
            self.assertEqual(raw[2:],[ [0,4,231],"return",None])
            self.assertEqual(ref["selected"],[raw[0][-1],raw[1][-1]])
            for i in ref["positions"]:
                owner=self.rows[i]
                self.assertEqual(ref["script"],owner["script"])
                self.assertEqual(ref["selected"],owner["selected"])
                if owner["status"]=="selected":
                    self.assertEqual(ref["section"],owner["section"])
                else:
                    self.assertNotEqual([owner["ordinal"],owner["group"]],ref["selected"])

    def test_no_script_crossing_or_duplicate_executions(self):
        self.assertEqual(len({(ref["script"],state) for ref,state,_ in self.cases.values()}),722)
        self.assertEqual(len({r["script"] for r in self.rows}),50)
        self.assertEqual(len({(r["script"],r["ordinal"]) for r in self.rows}),62)
