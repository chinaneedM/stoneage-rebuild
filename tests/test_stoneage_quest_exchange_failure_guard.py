"""Verify real temporary file boundaries, including injected publication faults."""
from collections import Counter
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_failure_guard as guard


class ExchangeFailureGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = guard._cases()
        cls.success = next(i for i, c in enumerate(cls.cases) if c.tag == "success")
        cls.paid = next(i for i, c in enumerate(cls.cases) if c.tag == "paid-insert" and c.cleared)

    def test_scope_and_only_one_successful_publication(self):
        saves = Counter()
        save = guard.LocalFilesystemPersistenceStore.save

        def counted(store, slot, payload):
            save(store, slot, payload)
            saves[store.root] += 1

        with patch.object(guard.LocalFilesystemPersistenceStore, "save", counted):
            result = guard.run()
        self.assertEqual(result, json.loads(json.dumps(result)))
        self.assertEqual((result["aborted"], result["retried"]), (102, 102))
        self.assertEqual(result["synthetic"], {"rejected": 4, "committed": 1})
        self.assertFalse(any(result["limits"].values()))
        self.assertEqual(result["unique_blocked"], 120)
        self.assertEqual(result["debit_conflicts"], dict(sections=21, rejected_after_grant=18,
                                                        partial_in_aborted=3, retried=21))
        self.assertEqual(Counter(saves.values()), {1: 124, 2: 1})
        self.assertTrue(all(not root.exists() for root in saves))
        groups = result["by_source"]
        self.assertEqual(groups["remaining"], dict(aborted=47, failed_after_charge=10,
            failed_after_debit=39, partial=3, causes=dict(capacity=3, insert=25, factory=19)))
        self.assertEqual((groups["handoff"]["aborted"], groups["windows"]["aborted"]), (15, 40))
        self.assertEqual(sum(g["partial"] for g in groups.values()), 9)

    def test_explicit_debits_compare_independent_plans_with_actual_unpaid_grants(self):
        keys, partial, held = set(), 0, 0
        for index, case in enumerate(self.cases):
            if case.plan is None:
                continue
            key = (case.path, case.ordinal)
            self.assertNotIn(key, keys)
            keys.add(key)
            with self.subTest(key=key), guard._Trial(index) as trial:
                before = dict(enumerate(case.ids, 5))
                draft, slots, failure = guard._stage(trial.snapshot, case)
                inventory = draft.session.player_state.inventory
                observed = {s.value + 5: v.template_id.value for s, v in inventory.items()}
                planned = dict(case.plan.post)
                self.assertNotEqual(planned, observed)
                self.assertTrue(before.items() <= observed.items())
                self.assertTrue(all(planned.get(n) != before[n] for n in case.plan.cleared))
                retained = before.keys() - set(case.plan.cleared)
                if retained:
                    held += 1
                    self.assertEqual({before[n] for n in retained},
                                     {2414} if "garuna" in case.path else {1982})
                    self.assertTrue(all(planned[n] == before[n] for n in retained))
                if failure:
                    partial += 1
                    self.assertEqual((case.source, len(before), slots), ("windows", 14, (19,)))
                    self.assertEqual(len(planned), 4)
                else:
                    self.assertEqual(case.source, "debit")
                    self.assertEqual(tuple(observed[n] for n in slots), case.requested)
                for _ in range(2):
                    token = trial.open()
                    self.assertEqual(trial.confirm(token), "aborted" if failure else "rejected")
                    self.assertEqual(trial.confirm(token), "stale")
                    self.assertTrue(trial.unchanged())
                    trial.reload()
        self.assertEqual((len(keys), partial, held), (21, 3, 3))

    def test_abort_occurs_after_wallet_and_inventory_changes_on_the_draft(self):
        paid, charged_only, partial = 0, 0, 0
        for index, case in enumerate(self.cases):
            if not case.failure or not (case.charge or case.inserted):
                continue
            with self.subTest(case=case.tag, path=case.path), guard._Trial(index) as trial:
                original = trial.snapshot
                draft, slots, failure = guard._stage(original, case)
                before, after = original.session.player_state, draft.session.player_state
                self.assertIsNot(before.inventory, after.inventory)
                self.assertEqual(failure, case.failure)
                if case.charge:
                    paid += 1
                    self.assertEqual(before.character.fields, {"gold": 33, "level": 11})
                    self.assertEqual(after.character.fields, {"gold": 0, "level": 11})
                    self.assertEqual(len(before.inventory), 1)
                    if case.path == "chatroom/ticket110":
                        charged_only += 1
                        self.assertEqual(after.inventory, before.inventory)
                    else:
                        self.assertFalse(after.inventory)
                else:
                    partial += 1
                    self.assertEqual(failure, "capacity")
                    self.assertEqual(len(after.inventory), 15)
                    self.assertEqual(len(slots), len(case.requested) - 1)
                    self.assertEqual(tuple(after.inventory[guard.InventorySlot(n - 5)].template_id.value
                                           for n in slots), case.requested[:-1])
                self.assertTrue(trial.unchanged())
                token = trial.open()
                self.assertEqual(trial.confirm(token), "aborted")
                self.assertIs(trial.snapshot, original)
                self.assertTrue(trial.unchanged())
                self.assertEqual(trial.confirm(token), "stale")
                self.assertEqual(trial.confirm(trial.open()), "aborted")
        self.assertEqual((paid, charged_only, partial), (10, 2, 9))

    def test_incorrect_debit_rejected_even_when_reward_inserted(self):
        controls = set()
        for index, case in enumerate(self.cases):
            if case.source != "synthetic" or case.tag == "success":
                continue
            controls.add(case.tag)
            with guard._Trial(index) as trial:
                _, slots, failure = guard._stage(trial.snapshot, case)
                self.assertIsNone(failure)
                self.assertEqual(len(slots), 1)
                self.assertEqual(trial.confirm(trial.open()), "rejected")
                self.assertTrue(trial.unchanged())
        self.assertEqual(controls, {"missing", "wrong_slot", "extra", "overcharge"})

    def test_case_identity_and_confirmation_lifetime(self):
        for invalid in (self.cases[0], -1, len(self.cases), False, 1.0):
            with self.assertRaises(ValueError):
                guard._Trial(invalid)
        with guard._Trial(self.paid) as left, guard._Trial(self.paid) as right:
            self.assertNotEqual(left.store.root, right.store.root)
            a, b = left.open(), right.open()
            self.assertEqual(left.confirm(b), "stale")
            self.assertEqual(left.confirm(a), "stale")
            self.assertEqual(right.confirm(b), "aborted")
            old = right.open()
            right.reload()
            self.assertEqual(right.confirm(old), "stale")
            old = right.open()
            with patch.object(guard.LocalFilesystemPersistenceStore, "load", side_effect=OSError):
                with self.assertRaises(OSError):
                    right.open()
            self.assertEqual(right.confirm(old), "stale")
            self.assertTrue(left.unchanged() and right.unchanged())

    def test_stage_exception_and_wrong_output_do_not_publish_or_allow_retry_by_token(self):
        with guard._Trial(self.success) as trial:
            token = trial.open()
            with patch.object(guard, "_reward", side_effect=ValueError("factory failed")):
                with self.assertRaisesRegex(ValueError, "factory failed"):
                    trial.confirm(token)
            self.assertEqual(trial.confirm(token), "stale")
            self.assertTrue(trial.unchanged())
            make = guard._reward
            with patch.object(guard, "_reward", lambda slot, n: make(slot, n + 1)):
                self.assertEqual(trial.confirm(trial.open()), "rejected")
            self.assertTrue(trial.unchanged())

    def test_intervening_save_or_memory_change_wins_over_staging(self):
        with guard._Trial(self.success) as trial, guard._Trial(self.paid) as other:
            stage = guard._stage
            saved = other.store.load(guard.SLOT)

            def change(snapshot, case):
                draft = stage(snapshot, case)
                trial.store.save(guard.SLOT, saved)
                return draft

            token = trial.open()
            player = trial.snapshot.session.player_state
            player.character = replace(player.character, fields={"gold": 98, "level": 1})
            self.assertEqual(trial.confirm(token), "stale")
            trial.reload()
            self.assertTrue(trial.unchanged())
            with patch.object(guard, "_stage", change):
                self.assertEqual(trial.confirm(trial.open()), "stale")
            self.assertEqual(trial.store.load(guard.SLOT), saved)
            trial.reload()
            self.assertIsNone(trial.open())

    def test_failed_replace_preserves_bytes_and_next_clean_attempt_commits_once(self):
        with guard._Trial(self.success) as trial:
            file, = trial.store.root.iterdir()
            payload = file.read_bytes()
            token = trial.open()
            with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                with self.assertRaises(OSError):
                    trial.confirm(token)
            self.assertEqual(list(trial.store.root.iterdir()), [file])
            self.assertEqual(file.read_bytes(), payload)
            self.assertTrue(trial.unchanged())
            self.assertEqual(trial.confirm(token), "stale")
            token = trial.open()
            self.assertEqual(trial.confirm(token), "committed")
            self.assertEqual(trial.confirm(token), "stale")
            trial.reload()
            player = trial.snapshot.session.player_state
            self.assertEqual(player.character.fields["gold"], 92)
            self.assertEqual(player.inventory[guard.InventorySlot(0)].template_id.value, 900004)
            self.assertIsNone(trial.open())


if __name__ == "__main__":
    unittest.main()
