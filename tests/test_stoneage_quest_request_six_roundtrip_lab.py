from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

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

    def test_matching_prompts_do_not_license_a_different_receipt(self):
        rows = lab.walk.report()["routes"]
        receipt = lab.evidence.report()
        for key, value in (("carrier_sha256", "0"*64), ("pins", []), ("limits", {}),
                           ("failures", {}), ("schema", "unknown"), ("no_indexed_issue", []),
                           ("offer_return", True)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                lab._join(rows, dict(receipt, **{key: value}))

    def finish(self, trial):
        for step in trial.steps:
            if isinstance(step, lab.travel._Move):
                self.assertTrue(trial.travel(*step.ticket))
            else:
                page = trial.open(step.path)
                for reply in step.replies:
                    page = trial.respond(step.path, page, reply)
                self.assertIn(page, ("committed", "closed"))
            trial.reopen()
        self.assertEqual(trial.index, 12)

    def test_failed_read_invalidates_offer_and_confirmation(self):
        with lab._Trial(next(iter(lab.NAMES))) as trial:
            self.finish(trial)
            before = trial.store.load(lab.travel.SLOT)
            for action in (trial.reload, trial.reopen):
                for button in (4, 1):
                    page = trial.offer()
                    if button == 1:
                        page = trial.decide(page, 4)
                    with patch.object(lab.travel.LocalFilesystemPersistenceStore, "load",
                                      side_effect=OSError("interrupted read")), self.assertRaises(OSError):
                        action()
                    self.assertEqual(trial.decide(page, button), "stale")
                    trial.reopen()
                    self.assertEqual(trial.store.load(lab.travel.SLOT), before)
            final = trial.decide(trial.offer(), 4)
            with patch.object(lab.travel, "LocalFilesystemPersistenceStore",
                              side_effect=OSError("adapter failure")), self.assertRaises(OSError):
                trial.reopen()
            self.assertEqual(trial.decide(final, 1), "stale")
            self.assertEqual(trial.decide(trial.decide(trial.offer(), 4), 1), "service_stop")
            self.assertEqual(trial.store.load(lab.travel.SLOT), before)

    def test_foreign_final_saves_and_tokens_even_with_identical_bags(self):
        left, right = tuple(lab.NAMES)[:2]
        with lab._Trial(left) as a, lab._Trial(right) as b:
            self.finish(a)
            self.finish(b)
            self.assertEqual(a.steps[-2].post_slots, b.steps[-2].post_slots)
            before, foreign = (t.store.load(lab.travel.SLOT) for t in (a, b))
            self.assertNotEqual(before, foreign)
            first, second = (t.decide(t.offer(), 4) for t in (a, b))
            self.assertEqual(a.decide(second, 1), "stale")
            self.assertEqual(a.decide(first, 1), "stale")
            self.assertEqual(b.decide(second, 1), "service_stop")
            last = a.decide(a.offer(), 4)
            a.store.save(lab.travel.SLOT, foreign)
            with self.assertRaises(ValueError):
                a.reopen()
            self.assertEqual(a.offer(), "held")
            a.store.save(lab.travel.SLOT, before)
            a.reopen()
            self.assertEqual(a.decide(last, 1), "stale")
            self.assertEqual(a.store.load(lab.travel.SLOT), before)

    def test_stop_token_is_bound_to_the_last_page_and_slot(self):
        name = next(iter(lab.NAMES))
        with lab._Trial(name) as trial:
            self.assertEqual(trial.offer(), "held")
            self.finish(trial)
            before = trial.store.load(lab.travel.SLOT)
            first = trial.offer()
            with self.assertRaises(TypeError):
                vars(first)["header"] = tuple(lab.evidence.service.FINAL)
            with self.assertRaises(AttributeError):
                object.__setattr__(first, "header", tuple(lab.evidence.service.FINAL))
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

    def test_inspection_runs_once_after_the_last_successful_read(self):
        name = next(iter(lab.NAMES))
        seen = []

        def inspect(trial):
            self.assertIsNone(trial.pending)
            self.assertIsNone(trial.next)
            self.assertTrue(trial.clean())
            self.assertEqual(trial.store.load(lab.travel.SLOT), trial.images[-1])
            seen.append((trial.name, trial.index))

        self.assertEqual(lab._exercise(name, inspect_saved=inspect), lab._exercise(name))
        self.assertEqual(seen, [(name, 12)])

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
