from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_six_roundtrip_lab as lab


class SixTravelLab(unittest.TestCase):
    def test_full_matrix_stops_before_service(self):
        data = lab.report()
        self.assertFalse(any(data["limits"].values()))
        routes = data["routes"]
        self.assertEqual(len(routes), 16)
        self.assertEqual(Counter(r["roundtrip_steps"] for r in routes.values()), {768: 4, 770: 8, 772: 4})
        for name, r in routes.items():
            self.assertEqual(r["saved"], 12)
            self.assertEqual(r["birth"], lab._Trial.hometowns[name])
            self.assertEqual(r["slots"], [(5, 2427), (6, 2414), (7, 2414)])
            self.assertEqual((r["now"], r["end"], r["stop"]), ([6], [1], "service_stop"))

    def test_altered_direction_or_partial_return_is_not_accepted(self):
        rows = lab.walk.report()["routes"]
        receipt = lab.evidence.report()
        for key, value in (("steps", 385), ("stand", [4000, 71, 97]), ("facing", False), ("complete", False)):
            forged = deepcopy(rows)
            forged[0][key] = value
            with self.assertRaises(ValueError):
                lab._join(forged, receipt)
        for i in (0, -1):
            forged = deepcopy(receipt)
            forged["offer"][i][4] = [["finish", 6]]
            with self.assertRaises(ValueError):
                lab._join(rows, forged)

    def test_stop_token_is_bound_to_the_last_page_and_slot(self):
        name = next(iter(lab.NAMES))
        with lab._Trial(name) as trial:
            self.assertEqual(trial.offer(), "held")
            for step in trial.steps:
                if isinstance(step, lab.travel._Move):
                    self.assertTrue(trial.travel(*step.ticket))
                else:
                    page = trial.open(step.path)
                    for reply in step.replies:
                        page = trial.respond(step.path, page, reply)
                trial.reopen()
            before = trial.store.load(lab.travel.SLOT)
            first = trial.offer()
            self.assertEqual(trial.decide(lab._Offer(first.header), 4), "stale")
            self.assertEqual(trial.decide(first, 4), "stale")
            self.assertEqual(trial.decide(trial.offer(), 1), "invalid_response")
            final = trial.decide(trial.offer(), 4)
            self.assertEqual(trial.decide(final, True), "stale")
            self.assertEqual(trial.respond(lab.evidence.PATHS[61], trial.offer(), 4), "stale")
            self.assertEqual(trial.store.load(lab.travel.SLOT), before)
            final = trial.decide(trial.offer(), 4)
            trial.store.save(lab.travel.SLOT, trial.images[-2])
            self.assertEqual(trial.decide(final, 1), "stale")
            self.assertEqual(trial.offer(), "held")

    def test_distinct_trip_inputs_require_distinct_profiles(self):
        self.assertEqual(len(set(lab.NAMES.values())), 16)
        for plan in lab._plans().values():
            issue = plan[2][-2]
            self.assertEqual(issue.slots, ((5, 2427),))
            self.assertEqual(issue.incoming, ((6, 2414), (7, 2414)))
            self.assertEqual((issue.commit_index, issue.replies), (1, (4, 1)))
            self.assertEqual(issue.before.end, issue.after.end)


if __name__ == "__main__":
    unittest.main()
