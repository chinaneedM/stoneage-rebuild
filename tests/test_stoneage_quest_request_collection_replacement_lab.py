from copy import deepcopy
from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collection_replacement_lab as lab

SLOT = lab.SLOT
Store = lab.disk.LocalFilesystemPersistenceStore


def _bag(trial):
    return {k.value+5: (v.template_id.value, v.view["origin"]["step"])
            for k, v in trial.actor.session.player_state.inventory.items()}


class ReplacementTests(unittest.TestCase):
    def test_only_pinned_inputs_and_measured_revisits_are_accepted(self):
        for key in ((False,), (0, False), (1,), (14,), (0, 4), (2, 20), (2, 0, "factory"),
                    (0, 5.0), (2, 5, "other")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                lab.Trial(*key)
        plans = deepcopy(dict(lab.source.plans()))
        plans[2, 19, None][3]["header"] = [0, 4, 231]
        with self.assertRaises(ValueError):
            lab._bind(plans)

    def test_opening_writes_once_before_receipt_and_preserves_other_slots(self):
        for mask, hole, k in ((0, None, 5), (12, None, 7), (4, 5, 5), (2, 19, 19)):
            with self.subTest(mask=mask, hole=hole), lab.Trial(mask, hole) as trial:
                before = trial.store.load(SLOT)
                expected = _bag(trial)
                page = trial.open(13)
                self.assertEqual(page.header, (4, 231))
                expected[k] = (2431, 1)
                self.assertEqual(_bag(trial), expected)
                committed = trial.store.load(SLOT)
                self.assertNotEqual(before, committed)
                self.assertEqual(lab.disk.encode(trial.actor), committed)
                with patch.object(Store, "save", side_effect=AssertionError("repeated save")):
                    with self.assertRaises(ValueError):
                        trial.open()
                    self.assertIsNone(trial.respond(page, 13, 4))
                    with self.assertRaises(ValueError):
                        trial.respond(page, 13, 4)
                    self.assertFalse(trial.reopen())
                    held = trial.open()
                    self.assertEqual(held.header, (12, 232))
                    with self.assertRaises(ValueError):
                        trial.respond(held, 13, 4)
                    self.assertEqual(trial.store.load(SLOT), committed)

    def test_both_failed_awards_keep_before_image_and_retry_on_new_opening(self):
        for fault in ("factory", "insert"):
            for interrupted in (False, True):
                with self.subTest(fault=fault, lost=interrupted), lab.Trial(6, 11, fault) as trial:
                    before = trial.store.load(SLOT)
                    expected = _bag(trial)
                    with patch.object(Store, "save", side_effect=AssertionError("credited a failure")):
                        failed = trial.open()
                        self.assertEqual(failed.header, (4, 231))
                        if interrupted:
                            self.assertTrue(trial.reopen())
                        else:
                            self.assertIsNone(trial.respond(failed, 13, 4))
                        self.assertEqual(trial.store.load(SLOT), before)
                    page = trial.open()
                    expected[11] = (2431, 2)
                    self.assertEqual(_bag(trial), expected)
                    self.assertIsNone(trial.respond(page, 13, 4))
                    with self.assertRaisesRegex(ValueError, "no recorded opening"):
                        trial.open()
                    self.assertFalse(trial.reopen())
                    with self.assertRaisesRegex(ValueError, "no recorded opening"):
                        trial.open()
                    self.assertEqual(_bag(trial), expected)

    def test_failed_first_opening_does_not_authorize_a_prefilled_retry_image(self):
        with lab.Trial(2, 5, "factory") as trial:
            old = trial.store.load(SLOT)
            trial.open()
            trial.store.save(SLOT, trial._after)
            with self.assertRaises(ValueError):
                trial.reopen()
            self.assertEqual(lab.disk.encode(trial.actor), old)
            trial.store.save(SLOT, old)
            self.assertTrue(trial.reopen())
            receipt = trial.open()
            self.assertEqual(_bag(trial)[5], (2431, 2))
            self.assertFalse(trial.reopen())
            with self.assertRaises(ValueError):
                trial.respond(receipt, 13, 4)
            with self.assertRaisesRegex(ValueError, "no recorded opening"):
                trial.open()

    def test_full_bag_never_commits_and_never_gets_an_issued_item(self):
        with lab.Trial(10, 0) as trial:
            initial = trial.store.load(SLOT)
            with patch.object(Store, "save", side_effect=AssertionError("full bag write")):
                for _ in range(2):
                    page = trial.open()
                    self.assertEqual(page.header, (1, 231))
                    self.assertIsNone(trial.respond(page, 13, 1))
                    self.assertTrue(trial.reopen())
                    self.assertEqual(trial.store.load(SLOT), initial)
                    self.assertNotIn(2431, [v for v, _ in _bag(trial).values()])

    def test_changed_input_identity_or_site_cannot_open_a_new_award(self):
        with lab.Trial(6, 9) as trial, lab.Trial(6, 9) as peer:
            initial = trial.store.load(SLOT)
            for site in (13.0, 45, True):
                with self.assertRaises(ValueError):
                    trial.open(site)
            for attr in ("actor", "store"):
                setattr(trial, attr, getattr(peer, attr))
                with self.assertRaises(ValueError):
                    trial.open()
                self.assertTrue(trial.reopen())
            trial.actor.session.player_state.inventory.clear()
            with self.assertRaisesRegex(ValueError, "^stale collection actor$"):
                trial.open()
            self.assertEqual(trial.store.load(SLOT), initial)
            self.assertEqual(peer.store.load(SLOT), initial)

    def test_reloaded_copied_foreign_or_changed_receipts_never_undo_a_grant(self):
        with lab.Trial(2) as peer:
            foreign = peer.open()
            for mode in ("lost", "copy", "foreign", "header", "bag", "site", "button"):
                with self.subTest(mode=mode), lab.Trial(2) as trial:
                    page = trial.open()
                    raw = trial.store.load(SLOT)
                    if mode == "lost":
                        self.assertFalse(trial.reopen())
                    if mode == "header":
                        object.__setattr__(page, "header", (4.0, 231))
                    if mode == "bag":
                        trial.actor.session.player_state.inventory.clear()
                    token = {"copy": replace(page), "foreign": foreign}.get(mode, page)
                    with self.assertRaises(ValueError):
                        trial.respond(token, 45 if mode == "site" else 13, 4.0 if mode == "button" else 4)
                    with self.assertRaises(ValueError):
                        trial.respond(page, 13, 4)
                    self.assertFalse(trial.reopen())
                    self.assertEqual(trial.open().header, (12, 232))
                    self.assertEqual(trial.store.load(SLOT), raw)

    def test_staging_must_preserve_both_originals_and_complete_draft(self):
        stage = lab.disk._stage
        for mode in ("actor", "disk", "draft", "reentry"):
            with self.subTest(mode=mode), lab.Trial(8, 12) as trial:
                initial = trial.store.load(SLOT)

                def interfere(*args):
                    draft = stage(*args)
                    if mode == "actor":
                        trial.actor.session.player_state.inventory.clear()
                    elif mode == "disk":
                        trial.store.save(SLOT, initial + " ")
                    elif mode == "draft":
                        draft.session.player_state.inventory.clear()
                    else:
                        trial.open()
                    return draft

                with patch.object(lab.disk, "_stage", interfere), self.assertRaises(ValueError):
                    trial.open()
                self.assertEqual(trial.store.load(SLOT), initial + " " if mode == "disk" else initial)

    def test_failed_replace_lost_return_and_external_rewind(self):
        save = Store.save

        def lost_ack(*args):
            save(*args)
            raise OSError("lost return")

        with lab.Trial(6, 7) as trial:
            initial = trial.store.load(SLOT)
            with patch("os.replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
                trial.open()
            self.assertTrue(trial.reopen())
            self.assertEqual(trial.store.load(SLOT), initial)
            with patch.object(Store, "save", lost_ack), self.assertRaises(OSError):
                trial.open()
            self.assertFalse(trial.reopen())
            self.assertEqual(trial.open().header, (12, 232))
            self.assertEqual(_bag(trial)[7], (2431, 1))
            trial.store.save(SLOT, initial)
            with self.assertRaisesRegex(ValueError, "rewound"):
                trial.reopen()
            with self.assertRaises(ValueError):
                trial.open()
        with self.assertRaises(ValueError):
            trial.reopen()
