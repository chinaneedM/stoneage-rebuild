from copy import deepcopy
import unittest

from tools import stoneage_quest_request_event21_boundary as audit


class Event21BoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.stop = cls.doc["routes"]["initial"][-1]
        cls.row = audit.service.verified_row(audit.service.cases()[28])
        cls.sample, = [s for s in audit.random_inputs.cases().values() if s["script"] == audit.SITE]
        cls.arg = audit.operands.by_section()[audit.SITE, 1]

    def test_equal_state_and_prompts_do_not_supply_a_selection(self):
        independent = self.doc["independent"]
        self.assertEqual(self.stop["previous_visit"], 3)
        self.assertEqual(self.stop["before"], independent["before"])
        self.assertEqual(independent["cancel"], [8])
        self.assertEqual(independent["confirmation"]["replies"], [4, 1])
        self.assertEqual((independent["event"], independent["selected"]), (22, [1, 1]))
        self.assertEqual(independent["debit"], "not_entered")
        self.assertNotIn("selected", self.stop)
        for r in (self.stop, independent):
            self.assertFalse({"post", "reward", "completed", "inserted"}.intersection(r))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_eight_openings_separate_different_inputs_and_missing_replies(self):
        openings = {r["opening"]: r["comparisons"] for r in self.doc["openings"]}
        self.assertEqual(set(openings), set(range(30, 38)))
        for index, case, step in ((30, "later", 1), (33, "initial", 2), (34, "initial", 3), (35, "initial", 5)):
            self.assertEqual(openings[index], [dict(case=case, step=step, different=[])])
        for i, step in ((32, 2), (36, 0)):
            self.assertEqual(openings[i], [dict(case="later", step=step, different=["completed"])])
        self.assertEqual([openings[31], openings[37]], [[], []])

    def test_supplied_flag_is_not_a_service_result(self):
        silent, = self.doc["routes"]["without_22"]
        first, mid, last = self.doc["routes"]["later"]
        self.assertEqual(self.stop["before"], silent["before"])
        self.assertEqual(silent["before"], silent["post"])
        self.assertEqual(first["before"][2], [20, 22])
        self.assertEqual(first["inserted"], [[5, 2488]])
        self.assertEqual(first["post"], mid["post"])
        self.assertEqual(last["removed"], [[5, 2488, 0]])
        self.assertEqual(last["inserted"], [[5, 2489]])
        self.assertEqual(self.doc["independent"]["declaration"]["slots"], list(range(2490, 2495)))

    def test_offers_and_seven_message_controls_keep_their_own_selections(self):
        self.assertEqual([r["selected"] for r in self.doc["offers"]], [[1, 1], [-1, -1], [5, 1]])
        base, ended = self.doc["messages"][3::3]
        self.assertEqual([base["id"], ended["id"]], ["flag:59", "flag:62"])
        self.assertEqual([base["selected"], ended["selected"]], [[1, 1], [3, 1]])
        self.assertEqual(audit._diff(base["before"], ended["before"]), ["completed"])
        self.assertTrue(all(r["post"] == r["before"] for r in self.doc["messages"]))

    def test_cannot_graft_independent_selection_or_later_state(self):
        for key, value in (("selected", [1, 1]), ("post", self.doc["routes"]["later"][0]["before"]),
                           ("replies", [4, True]), ("award", 2490), ("trace", "0"*64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit._decision(dict(self.stop, **{key: value}), self.row, self.sample, self.arg)

    def test_source_and_candidate_list_cannot_replace_observation(self):
        for row, sample, arg in ((dict(self.row, debit="slot_cleared"), self.sample, self.arg),
                                 (self.row, dict(self.sample, remaining=[[5, 2490]]), self.arg),
                                 (self.row, self.sample, dict(self.arg, slots=[2488])),
                                 (self.row, self.sample, dict(self.arg, ordinal=0))):
            with self.assertRaises(ValueError):
                audit._decision(self.stop, row, sample, arg)

    def test_independent_input_cannot_replace_continuous_predecessor(self):
        doc = deepcopy(self.doc)
        routes = doc["routes"]
        routes["initial"][-1]["before"] = routes["later"][0]["before"]
        altered = [dict(case=k, steps=v, source=audit.split.NAME) for k, v in routes.items()]
        with self.assertRaises(ValueError):
            audit._routes(dict(histories=altered))
        self.assertEqual(audit.report()["routes"]["initial"][-1]["before"][2], [20])

    def test_completion_control_cannot_be_erased(self):
        flags = deepcopy(self.doc["messages"])
        flags[-1]["before"] = flags[-1]["post"] = flags[3]["before"]
        with self.assertRaises(ValueError):
            audit._messages(flags)


if __name__ == "__main__":
    unittest.main()
