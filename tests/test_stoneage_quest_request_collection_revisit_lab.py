from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collection_revisit_lab as lab

SLOT = lab.SLOT
Store = lab.disk.LocalFilesystemPersistenceStore


class ChoiceSaveTests(unittest.TestCase):
    def test_inputs_cannot_skip_the_successful_first_contact(self):
        for args in ((0, 0, True), (14, None, True), (15, 5, False), (0, True, False),
                     (False, 10, True), (12, 19, 1)):
            with self.subTest(args=args), patch.object(Store, "save") as save, self.assertRaises(ValueError):
                lab.Trial(*args[:2], interrupted=args[-1])
            save.assert_not_called()

    def test_same_live_slot_and_no_regrant_on_receipt(self):
        save = Store.save
        for restart in (False, True):
            for button in (8, 4):
                with patch.object(Store, "save", autospec=True, side_effect=save) as calls, \
                        lab.Trial(12, 18, interrupted=restart) as trial:
                    original = trial.store.load(SLOT)
                    self.assertIs(trial.store, trial._initial.store)
                    self.assertIs(trial.actor, trial._initial.actor)
                    self.assertEqual(calls.call_count, 2)
                    ack = trial.respond(trial.open(), 13, button)
                    actual = trial.store.load(SLOT)
                    self.assertEqual(actual == original, button == 8)
                    self.assertIsNone(trial.respond(ack, 13, 1))
                    self.assertEqual(trial.store.load(SLOT), actual)
                    self.assertEqual(calls.call_count, 2 + (button == 4))
                    self.assertEqual(trial.reopen(), button == 8)
                    items = trial.actor.session.player_state.inventory
                    self.assertEqual([(k.value+5, item.view["origin"]["step"]) for k, item in items.items()
                                      if item.template_id.value == 2431], [(18, 1)])

    def test_stale_and_foreign_pages_cannot_clear_an_active_task(self):
        with lab.Trial(2, 19, interrupted=True) as trial, lab.Trial(2, 19, interrupted=True) as other:
            old = trial.store.load(SLOT)
            for token in (trial._old, other.open(), replace(trial.open())):
                with self.assertRaises(ValueError):
                    trial.respond(token, 13, 4)
                self.assertEqual(trial.store.load(SLOT), old)
                trial.reopen()
                trial.open()

    def test_changed_actor_before_confirmation_and_after_commit(self):
        for confirmed in (True, False):
            with lab.Trial(4, 7, interrupted=False) as trial:
                page = trial.open()
                if confirmed:
                    page = trial.respond(page, 13, 4)
                before = trial.store.load(SLOT)
                trial.actor.session.player_state.inventory.clear()
                with self.assertRaisesRegex(ValueError, "stale collection actor"):
                    trial.respond(page, 13, 1 if confirmed else 4)
                self.assertEqual(trial.store.load(SLOT), before)
                self.assertNotEqual(trial.reopen(), confirmed)

    def test_lost_decision_ack_and_failed_write_recover_different_images(self):
        save = Store.save

        def interrupted(*args):
            save(*args)
            raise OSError("lost receipt")

        with lab.Trial(0, None, interrupted=True) as trial:
            original = trial.store.load(SLOT)
            with patch("os.replace", side_effect=OSError("not written")), self.assertRaises(OSError):
                trial.respond(trial.open(), 13, 4)
            self.assertTrue(trial.reopen())
            self.assertEqual(trial.store.load(SLOT), original)
            with patch.object(Store, "save", interrupted), self.assertRaises(OSError):
                trial.respond(trial.open(), 13, 4)
            self.assertFalse(trial.reopen())
            committed = trial.store.load(SLOT)
            self.assertNotEqual(committed, original)
            trial.store.save(SLOT, original)
            with self.assertRaises(ValueError):
                trial.reopen()
            with self.assertRaises(ValueError):
                trial._initial.reopen()
            self.assertEqual(lab.disk.encode(trial.actor), committed)
            with self.assertRaises(ValueError):
                trial.open()
            trial.store.save(SLOT, committed)
            self.assertFalse(trial.reopen())
            with self.assertRaises(ValueError):
                trial.open()

    def test_wrong_site_cannot_authorize_a_later_abandonment_by_reloading(self):
        with lab.Trial(4, 7, interrupted=False) as peer:
            peer.respond(peer.open(), 13, 4)
            abandoned = peer.store.load(SLOT)
        with lab.Trial(4, 7, interrupted=False) as trial:
            original = trial.store.load(SLOT)
            with self.assertRaises(ValueError):
                trial.respond(trial.open(), 45, 4)
            trial.store.save(SLOT, abandoned)
            with self.assertRaises(ValueError):
                trial.reopen()
            trial.store.save(SLOT, original)
            self.assertTrue(trial.reopen())
            ack = trial.respond(trial.open(), 13, 8)
            self.assertIsNone(trial.respond(ack, 13, 1))
            self.assertEqual(trial.store.load(SLOT), original)
