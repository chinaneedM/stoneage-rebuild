from copy import deepcopy
from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collection_retry_lab as lab


Store = lab.disk.LocalFilesystemPersistenceStore


def _bag(trial):
    session = lab.disk.seq._decode(trial.profile, trial.store.load(lab.SLOT)).session
    return {k.value+5: (v.template_id.value, v.view["origin"]["step"])
            for k, v in session.player_state.inventory.items()}


class CollectionRetryTests(unittest.TestCase):
    def test_unbound_arrangements_and_tampered_service_observation_cannot_open_a_slot(self):
        with patch.object(Store, "save") as save:
            for key in ((13.0, "open", 0), (45, "full", True), (45, "materials", 0),
                        (13, "full", -1), (13, "open", 15), (13, [], 0)):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    lab.Trial(*key)
            forged = deepcopy(dict(lab.retry.plans()))
            forged[45, "open", 0][2][0]["inserted"].clear()
            with self.assertRaises(ValueError):
                lab._bind(forged)
            save.assert_not_called()

    def test_service_stop_never_creates_a_draft_even_if_insertion_was_observed(self):
        with patch.object(lab, "_target", side_effect=AssertionError("service target")), \
                lab.Trial(45, "double-2763", 11) as trial:
            before = trial.store.load(lab.SLOT)
            self.assertEqual(sum(v[0] == 2763 for v in _bag(trial).values()), 2)
            with patch.object(lab.disk, "_stage", side_effect=AssertionError("service draft")), \
                    patch.object(Store, "save", side_effect=AssertionError("service write")):
                for fault in lab.retry.FAULTS:
                    attempt = trial.begin(fault)
                    self.assertFalse(trial.apply(attempt))
                    self.assertTrue(trial.reopen())
                    self.assertEqual(trial.store.load(lab.SLOT), before)
                    with self.assertRaises(ValueError):
                        trial.apply(attempt)

    def test_failed_return_then_new_attempt_preserves_surviving_slot_identities(self):
        for layout in ("double-2431", "materials-open"):
            for fault in ("factory", "insert"):
                with self.subTest(layout=layout, fault=fault), lab.Trial(13, layout, 13) as trial:
                    before = trial.store.load(lab.SLOT)
                    root = trial.store.root
                    bag = _bag(trial)
                    survivors = {k: v for k, v in bag.items() if v[0] == 2479}
                    if layout == "materials-open":
                        self.assertNotIn(5, bag)
                        self.assertNotIn((2431, 0), bag.values())
                    else:
                        self.assertEqual(list(bag.values()).count((2431, 0)), 2)
                    with patch.object(Store, "save", side_effect=AssertionError("reward missing")):
                        self.assertFalse(trial.apply(trial.begin(fault)))
                        self.assertTrue(trial.reopen())
                        self.assertEqual(trial.store.load(lab.SLOT), before)
                    attempt = trial.begin()
                    self.assertTrue(trial.apply(attempt))
                    self.assertFalse(trial.reopen())
                    survivors[next(i for i in range(5, 20) if i not in survivors)] = (2450, 1)
                    self.assertEqual(_bag(trial), survivors)
                    with self.assertRaises(ValueError):
                        trial.apply(attempt)
                    with self.assertRaises(ValueError):
                        trial.begin()
                self.assertFalse(root.exists())
                with self.assertRaises(ValueError):
                    trial.reopen()

    def test_wrong_profile_stale_and_foreign_attempts_are_rejected(self):
        with lab.Trial(13, "full", 0) as left, lab.Trial(13, "full", 1) as right:
            with self.assertRaises(ValueError):
                left.begin("unobserved")
            token = left.begin()
            with self.assertRaises(ValueError):
                left.begin()
            with self.assertRaises(ValueError):
                left.apply(replace(token))
            with self.assertRaises(ValueError):
                left.apply(right.begin())
            self.assertTrue(left.reopen())
            with self.assertRaises(ValueError):
                left.apply(token)
            token = left.begin()
            other = right.store.load(lab.SLOT)
            left.store.save(lab.SLOT, other)
            original = left.store
            with self.assertRaises(ValueError):
                left.apply(token)
            with self.assertRaises(ValueError):
                left.reopen()
            self.assertIs(left.store, original)
            self.assertEqual(left.store.load(lab.SLOT), other)

    def test_verified_reward_rejects_a_replayed_input_before_or_after_reopen(self):
        for reopened in (False, True):
            with self.subTest(reopened=reopened), lab.Trial(13, "materials", 7) as trial:
                before = trial.store.load(lab.SLOT)
                self.assertTrue(trial.apply(trial.begin()))
                after = trial.store.load(lab.SLOT)
                if reopened:
                    self.assertFalse(trial.reopen())
                store = trial.store
                store.save(lab.SLOT, before)
                with patch.object(Store, "save", side_effect=AssertionError("replayed reward")):
                    with self.assertRaises(ValueError):
                        trial.begin()
                    with self.assertRaises(ValueError):
                        trial.reopen()
                    self.assertIs(trial.store, store)
                    self.assertEqual(store.load(lab.SLOT), before)
                store.save(lab.SLOT, after)
                self.assertFalse(trial.reopen())
                with self.assertRaises(ValueError):
                    trial.begin()

    def test_known_reward_without_a_write_cannot_replace_the_input(self):
        with lab.Trial(13, "full", 3) as trial:
            store = trial.store
            before = store.load(lab.SLOT)
            attempt = trial.begin()
            store.save(lab.SLOT, trial._after)
            with self.assertRaises(ValueError):
                trial.reopen()
            self.assertIs(trial.store, store)
            store.save(lab.SLOT, before)
            with self.assertRaises(ValueError):
                trial.apply(attempt)
            self.assertTrue(trial.reopen())
            self.assertTrue(trial.apply(trial.begin()))

    def test_mutated_failure_token_cannot_become_a_success(self):
        with lab.Trial(13, "materials", 7) as trial:
            attempt = trial.begin("factory")
            object.__setattr__(attempt, "fault", None)
            with patch.object(Store, "save", side_effect=AssertionError("unexpected grant")):
                with self.assertRaisesRegex(ValueError, "changed collection fault"):
                    trial.apply(attempt)
                with self.assertRaises(ValueError):
                    trial.apply(attempt)
            self.assertTrue(trial.reopen())
            self.assertTrue(trial.apply(trial.begin()))

    def test_stale_disk_or_missing_reward_during_staging_blocks_commit(self):
        stage = lab.disk._stage
        for stale in (True, False):
            with self.subTest(stale=stale), lab.Trial(13, "open", 5) as trial:
                before = trial.store.load(lab.SLOT)

                def interfere(*args):
                    draft = stage(*args)
                    if stale:
                        trial.store.save(lab.SLOT, before + " ")
                    else:
                        draft.session.player_state.inventory.clear()
                    return draft

                with patch.object(lab.disk, "_stage", interfere), self.assertRaises(ValueError):
                    trial.apply(trial.begin())
                self.assertEqual(trial.store.load(lab.SLOT), before + " " if stale else before)

    def test_failed_replace_and_lost_ack_are_resolved_by_reading_actual_bytes(self):
        save = Store.save

        def lost_ack(*args):
            save(*args)
            raise OSError("lost acknowledgement")

        with lab.Trial(13, "materials", 7) as trial:
            before = trial.store.load(lab.SLOT)
            with patch("os.replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
                trial.apply(trial.begin())
            self.assertFalse(list(trial.store.root.glob("*.tmp")))
            with self.assertRaises(ValueError):
                trial.begin()
            self.assertTrue(trial.reopen())
            self.assertEqual(trial.store.load(lab.SLOT), before)
            with patch.object(Store, "save", lost_ack), self.assertRaises(OSError):
                trial.apply(trial.begin())
            self.assertFalse(trial.reopen())
            self.assertEqual(list(_bag(trial).values()).count((2450, 1)), 1)
            with self.assertRaises(ValueError):
                trial.begin()
            trial.store.save(lab.SLOT, before)
            with self.assertRaises(ValueError):
                trial.reopen()
            with self.assertRaises(ValueError):
                trial.begin()
