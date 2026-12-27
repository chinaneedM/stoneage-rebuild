from collections import defaultdict
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_revisit_guard as guard


class RevisitGuardTests(unittest.TestCase):
    def test_all_paired_contacts_stay_off_disk(self):
        summary = guard.report()
        self.assertEqual(summary["profiles"], 117)
        self.assertEqual(summary["first"], {"incomplete": 39, "retained": 78})
        self.assertEqual(summary["unchanged_first_inputs"], 18)
        self.assertEqual(sum(summary["refused_followups"].values()), 117)
        self.assertFalse(any(summary["limits"].values()))

    def test_cold_orphans_never_attempt_replacement(self):
        for key in guard._pairs():
            pair = guard._pair(key)
            first = guard._record(pair, "first")
            second = guard._record(pair, "again")
            with self.subTest(key=key), guard._Trial(key) as trial:
                before = trial.store.load(guard.SLOT)
                root = trial.store.root
                self.assertIsNot(trial.store, trial.store)
                with patch.object(type(trial.store), "save", side_effect=AssertionError("unsafe save")):
                    self.assertEqual(trial.check(second), "orphan")
                    reason = trial.check(first)
                    self.assertIn(reason, ("incomplete", "retained"))
                    self.assertEqual(trial.check(second), "orphan")
                    self.assertEqual(trial.check(first), reason)
                    self.assertEqual(trial.store.load(guard.SLOT), before)
            self.assertFalse(root.exists())
            with self.assertRaises(ValueError):
                trial.check(first)

    def test_identical_input_still_needs_an_accepted_predecessor(self):
        pair = guard._pair("time-0-factory")
        first, second = (guard._record(pair, phase) for phase in ("first", "again"))
        self.assertEqual(first["before"], second["before"])
        self.assertEqual(first["row"]["inserted"], [])
        self.assertEqual(second["row"]["inserted"], [7])
        with guard._Trial(pair["key"]) as trial:
            self.assertEqual(trial.check(first), "incomplete")
            self.assertEqual(trial.check(second), "orphan")
            self.assertEqual(trial.check(dict(second, phase="first")), "unexpected")
            self.assertEqual(trial.check(dict(first, phase="again")), "unexpected")

    def test_foreign_control_same_bag_and_damaged_payload(self):
        left, right = "time-0-steady", "time-0-decline"
        first = guard._record(guard._pair(left), "first")
        other = guard._record(guard._pair(right), "first")
        self.assertEqual(first["before"], other["before"])
        with guard._Trial(left) as trial, guard._Trial(right) as foreign:
            self.assertEqual(trial.check(other), "unexpected")
            for text in (foreign.store.load(guard.SLOT), "", trial.store.load(guard.SLOT) + " "):
                trial.store.save(guard.SLOT, text)
                with self.assertRaises(ValueError):
                    trial.check(first)
                self.assertEqual(trial.store.load(guard.SLOT), text)

    def test_same_profile_unearned_completion_is_not_a_checkpoint(self):
        pair = guard._pair("53-active")
        # Fully encoded, matching profile. A completion and three rewards
        # still leave the original physical materials in place.
        slots, now, end, level, field = pair["first"]["post"]
        self.assertEqual((now, end), ([], [53]))
        state = guard.Start(tuple(v for _, v in slots), tuple(now), tuple(end), level, field)
        payload = guard.disk._image(guard._profile(pair), state, tuple(map(tuple, slots)), {})
        with guard._Trial(pair["key"]) as trial:
            trial.store.save(guard.SLOT, payload)
            for phase in ("first", "again"):
                with self.assertRaises(ValueError):
                    trial.check(guard._record(pair, phase))
                self.assertEqual(trial.store.load(guard.SLOT), payload)

    def test_inputs_do_not_collapse_when_both_contacts_look_the_same(self):
        # Each of these records has the same final inventory, before image
        # and two contact summaries. The input changed at a different phase.
        for suffix in ("2702", "2703", "2704", None):
            keys = [f"53-drop-{i}-{suffix}" if suffix else f"53-fill-{i}" for i in (1, 2)]
            left, right = map(guard._pair, keys)
            self.assertNotEqual(left["drift"], right["drift"])
            with self.subTest(keys=keys), guard._Trial(keys[0]) as trial:
                for phase in ("first", "again"):
                    self.assertEqual(left["before"], right["before"])
                    self.assertEqual(left[phase], right[phase])
                    foreign = guard._record(right, phase)
                    self.assertEqual(trial.check(dict(foreign, key=keys[0])), "unexpected")

    def test_changed_case_cannot_be_bound_to_a_new_name(self):
        original = guard._pair("28-factory")
        for damaged in (dict(original, key="28-insert"), dict(original, fault="insert"),
                        dict(original, ordinal=False), dict(original, first=original["again"])):
            with self.assertRaises(ValueError):
                guard._record(damaged, "first")

    def test_every_relabelled_lookalike_stays_foreign(self):
        # Enumerate all records indistinguishable under the former projection.
        for phase, expected in (("first", 188), ("again", 130)):
            groups = defaultdict(list)
            for key in guard._pairs():
                record = guard._record(guard._pair(key), phase)
                projection = [record[field] for field in ("event", "phase", "before", "row")]
                groups[guard.serialize(projection)].append(record)
            checked = 0
            for records in groups.values():
                if len(records) < 2:
                    continue
                for local in records:
                    key = local["key"]
                    with self.subTest(key=key, phase=phase), guard._Trial(key) as trial:
                        initial = trial.store.load(guard.SLOT)
                        with patch.object(type(trial.store), "save", side_effect=AssertionError("unexpected write")):
                            for other in records:
                                if other["key"] == key:
                                    continue
                                self.assertEqual(trial.check(dict(other, key=key)), "unexpected")
                                checked += 1
                            self.assertEqual(trial.store.load(guard.SLOT), initial)
            self.assertEqual(checked, expected)

    def test_same_start_and_finish_do_not_identify_the_granting_contact(self):
        groups = defaultdict(list)
        for key in guard._pairs():
            pair = guard._pair(key)
            group = guard.serialize([pair["event"], pair["script"], pair["ordinal"],
                                     pair["before"], pair["again"]["post"]])
            groups[group].append(pair)
        self.assertEqual(len(groups), 61)
        different = [g for g in groups.values() if len({guard.serialize(r["first"]["post"]) for r in g}) > 1]
        self.assertEqual((len(different), sum(map(len, different))), (10, 39))
        stats = guard._compare_inputs([guard._pair(k) for k in guard._pairs()])
        self.assertEqual(stats["inserted_at"], dict(neither=10, first=60, again=20, both=27))
        self.assertEqual((stats["endpoint_groups"], stats["shared_groups"], stats["shared_profiles"]),
                         (61, 27, 83))
        self.assertEqual(stats["different_first_posts"], [[r["key"] for r in g] for g in different])
        for group in different:
            self.assertEqual({(bool(r["first"]["inserted"]), bool(r["again"]["inserted"]))
                              for r in group}, {(True, False), (False, True)})
            outcomes = {r["outcome"] for r in group}
            self.assertIn(outcomes, ({"next_request", "replacement"}, {"retry", "cancelled", "expired"}))

    def test_end_flags_do_not_supply_missing_items(self):
        totals = guard._numbered_outcomes([guard._pair(k) for k in guard._pairs()])
        self.assertEqual(totals, {"4": {"still_short": 3},
                                  "28": {"full_first": 1, "completed_on_retry": 2, "still_short": 1},
                                  "53": {"full_first": 23, "still_short": 15}})
        for name, phase in (("28-insert", "again"), ("53-active", "first")):
            damaged = guard._pair(name)
            grant = damaged[phase]
            self.assertTrue(grant["inserted"])
            grant["post"][0][-1][1] += 1
            with self.assertRaises(ValueError):
                guard._numbered_outcomes([damaged])

        for field, value in (("inserted", [10.0]), ("requested", [2517, 2517]), ("stop", "pending")):
            damaged = guard._pair("28-insert")
            damaged["again"][field] = value
            with self.assertRaises(ValueError):
                guard._numbered_outcomes([damaged])

    def test_input_context_is_preserved_at_both_contacts(self):
        key = "53-drop-1-2702"
        pair = guard._pair(key)
        with guard._Trial(key) as trial:
            for phase in ("first", "again"):
                rec = guard._record(pair, phase)
                self.assertEqual(rec["inputs"]["before"], pair["before"])
                for field in ("script", "ordinal", "before", "fault", "target", "drift", "second_plan"):
                    fields = dict(rec["inputs"])
                    del fields[field]
                    self.assertEqual(trial.check(dict(rec, inputs=fields)), "unexpected")
                rec["inputs"]["drift"][0] = True
                self.assertEqual(trial.check(rec), "unexpected")
                self.assertEqual(pair, guard._pair(key))

    def test_preserve_exact_contacts_and_types(self):
        pair = guard._pair("28-factory")
        first, again = (guard._record(pair, phase) for phase in ("first", "again"))
        self.assertFalse(first["row"]["inserted"])
        self.assertTrue(again["row"]["inserted"])
        with guard._Trial(pair["key"]) as trial:
            for record in (first, again):
                for malformed in (None, {}, dict(record, verified=True),
                                  dict(record, event=28.0), dict(record, row=pair["before"])):
                    self.assertEqual(trial.check(malformed), "unexpected")
                wrong = deepcopy(record)
                wrong["row"]["post"][0][0][0] += 1
                self.assertEqual(trial.check(wrong), "unexpected")
                wrong = deepcopy(record)
                wrong["row"]["cleared"] = [5]
                self.assertEqual(trial.check(wrong), "unexpected")
            self.assertEqual(trial.check(first), "incomplete")
            self.assertEqual(trial.check(again), "orphan")
        with self.assertRaises(ValueError):
            guard._Trial("unknown")


if __name__ == "__main__":
    unittest.main()
