from copy import deepcopy
import unittest

from tools import stoneage_quest_request_keyword_paths as audit


class KeywordPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc, cls.paths = audit.collect()
        cls.stations = audit.endpoints.report()
        cls.entries = audit.kw.report()["entries"]

    def test_observation_counts(self):
        self.assertEqual(self.doc["summary"], dict(starts=4, empty_without_flags=2, stages=48, attempts=96,
                         outcomes=dict(selected=71,redirected=25), repeated_inputs=72,
                         exact_terminal_states=4,terminal_services_run=0))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_no_injected_state_or_second_grant(self):
        for path in self.paths:
            self.assertEqual(path["before"][0], [])
            state = path["initial"]
            self.assertEqual(len(path["steps"]), 12)
            for step in path["steps"]:
                self.assertEqual(step["before"], state)
                self.assertEqual(len(step["choices"]), 2)
                hits = 0
                for c in step["choices"]:
                    self.assertEqual(c["header"], [0,4,231])
                    if c["status"] == "selected":
                        self.assertEqual(c["post"], step["post"])
                        self.assertEqual(c["post"][1:], state[1:])
                        self.assertEqual((c["cleared"], c["inserted"]), ([5],[5]))
                        hits += 1
                    else:
                        self.assertEqual(c["post"], state)
                        self.assertEqual(c["ops"], [])
                self.assertGreater(hits,0)
                state = step["post"]
            self.assertEqual(path["terminal"]["before"], state)
            self.assertEqual(path["terminal"]["status"], "service_stop")
            self.assertNotIn("post",path["terminal"])

    def test_flag_17_and_two_different_sources(self):
        by_input = {(p["initial"][0][0][1],tuple(p["initial"][2])):p for p in self.paths}
        self.assertEqual(set(by_input), {(2552,()),(2552,(2,)),(2575,()),(2575,(17,))})
        for item, flag in ((2575,(17,)),(2552,(2,))):
            a,b = by_input[item,flag],by_input[item,()]
            self.assertNotEqual(a["terminal"]["script"], b["terminal"]["script"])
            self.assertEqual(a["terminal"]["debit_id"], b["terminal"]["debit_id"])
        for step in range(12):
            def hits(p):
                return {r["script"] for r in p["steps"][step]["choices"] if r["status"] == "selected"}
            self.assertFalse(hits(by_input[2575,(17,)]) & hits(by_input[2575,()]))

    def test_reject_lost_flag_or_injected_inventory(self):
        for field, value in ((2, []), (0, [[5,9999]])):
            runs = deepcopy(self.doc["runs"])
            runs[0][0][0][7][field] = value
            with self.assertRaises(ValueError):
                audit._package(self.stations,self.entries,runs)

    def test_cannot_substitute_another_terminal_with_the_same_item(self):
        altered = deepcopy(self.stations)
        altered["ends"][0]["before"][2] = [2]
        with self.assertRaises(ValueError):
            audit._package(altered,self.entries,self.doc["runs"])

    def test_swapping_steps_does_not_replay(self):
        runs = deepcopy(self.doc["runs"])
        runs[0][6],runs[0][7] = runs[0][7],runs[0][6]
        with self.assertRaises(ValueError):
            audit._package(self.stations,self.entries,runs)
