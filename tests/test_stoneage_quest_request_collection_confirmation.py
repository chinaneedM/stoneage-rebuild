from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collection_confirmation as windows

disk = windows.disk
SLOT = windows.SLOT
Store = disk.LocalFilesystemPersistenceStore


def _final(trial, n=13):
    return trial.respond(trial.open(), n, 4)


class CollectionConfirmationTests(unittest.TestCase):
    def test_commit_once_after_the_second_page_and_reload(self):
        with windows.Trial(13, "materials-open", 13) as trial:
            before = trial.store.load(SLOT)
            first = trial.open()
            self.assertEqual(first.header, (12, 235))
            with self.assertRaises(ValueError):
                trial.open()
            final = trial.respond(first, 13, 4)
            self.assertEqual(final.header, (1, 430))
            self.assertEqual(trial.store.load(SLOT), before)
            self.assertIs(trial.respond(final, 13, 1), True)
            saved = trial.store.load(SLOT)
            self.assertNotEqual(saved, before)
            self.assertEqual(disk.encode(trial.actor), saved)
            self.assertFalse(trial.reopen())
            bag = trial.actor.session.player_state.inventory
            self.assertEqual([v.template_id.value for v in bag.values() if v.template_id.value != 2479], [2450])
            with self.assertRaises(ValueError):
                trial.respond(final, 13, 1)
            with self.assertRaises(ValueError):
                trial.open()
        with self.assertRaises(ValueError):
            trial.reopen()

    def test_both_pages_reject_changed_item_origins_and_consume_the_token(self):
        for n in (13, 45):
            for index in (0, 1):
                with self.subTest(n=n, page=index), windows.Trial(n, "full", 7) as trial:
                    old = trial.store.load(SLOT)
                    token = _final(trial, n) if index else trial.open()
                    bag = trial.actor.session.player_state.inventory
                    item = next(v for v in bag.values() if v.template_id.value != 2479)
                    item.view["origin"]["step"] = 2
                    with self.assertRaisesRegex(ValueError, "^stale collection actor$"):
                        trial.respond(token, n, (4, 1)[index])
                    item.view["origin"]["step"] = 0
                    with self.assertRaises(ValueError):
                        trial.respond(token, n, (4, 1)[index])
                    self.assertEqual(trial.store.load(SLOT), old)
                    self.assertTrue(trial.reopen())

    def test_identical_actor_and_store_bytes_do_not_transfer_authority(self):
        with windows.Trial(13, "full", 0) as trial, windows.Trial(13, "full", 0) as peer:
            before = peer.store.load(SLOT)
            for attr in ("actor", "store"):
                token = _final(trial)
                setattr(trial, attr, getattr(peer, attr))
                with self.assertRaises(ValueError):
                    trial.respond(token, 13, 1)
                self.assertTrue(trial.reopen())
                self.assertEqual(trial.store.load(SLOT), before)
                self.assertEqual(peer.store.load(SLOT), before)

    def test_misrouted_tampered_and_non_integer_replies_are_rejected(self):
        with windows.Trial(13, "open", 0) as trial:
            for site, button in ((45, 1), (13.0, 1), (13, True), (13, 1.0), (13, 4), (13, 8)):
                with self.subTest(site=site, button=button), self.assertRaises(ValueError):
                    trial.respond(_final(trial), site, button)
            for name, value in (("header", (True, 430)), ("offset", True), ("index", 13.0)):
                token = _final(trial)
                object.__setattr__(token, name, value)
                with self.assertRaises(ValueError):
                    trial.respond(token, 13, 1)
            with self.assertRaises(ValueError):
                trial.respond(trial.open(), 13, 4, fault="insert")
            with self.assertRaises(ValueError):
                trial.respond(_final(trial), 13, 1, fault="unknown")
            self.assertTrue(trial.reopen())

    def test_old_copied_and_foreign_tokens_cannot_replace_a_live_one(self):
        with windows.Trial(13, "open", 0) as trial, windows.Trial(13, "open", 0) as peer:
            old = _final(trial)
            self.assertTrue(trial.reopen())
            for forged in (replace(old), old, _final(peer), None):
                valid = _final(trial)
                with self.assertRaises(ValueError):
                    trial.respond(forged, 13, 1)
                with self.assertRaises(ValueError):
                    trial.respond(valid, 13, 1)
                self.assertTrue(trial.reopen())

    def test_no_partial_service_commit_and_missing_reward_can_retry(self):
        for n in (13, 45):
            with windows.Trial(n, "full", 6) as trial:
                before = trial.store.load(SLOT)
                with patch.object(Store, "save", side_effect=AssertionError("partial write")):
                    for fault in ("factory", "insert"):
                        self.assertIs(trial.respond(_final(trial, n), n, 1, fault=fault), False)
                    if n == 45:
                        with patch.object(disk, "_stage", side_effect=AssertionError("fake return")):
                            self.assertIs(trial.respond(_final(trial, n), n, 1), False)
                    self.assertEqual(trial.store.load(SLOT), before)
                if n == 13:
                    self.assertTrue(trial.respond(_final(trial), 13, 1))

    def test_forged_service_result_cannot_authorize_a_commit(self):
        with windows.Trial(45, "open", 3) as trial, windows.Trial(13, "open", 3) as peer:
            before = trial.store.load(SLOT)
            token = _final(trial, 45)
            trial._save._steps = peer._save._steps
            trial._save._after = peer._save._after
            with self.assertRaisesRegex(ValueError, "unverified service return"):
                trial.respond(token, 45, 1)
            self.assertEqual(trial.store.load(SLOT), before)

    def test_live_or_disk_changes_during_draft_prevent_publication(self):
        stage = disk._stage
        for mode in ("actor", "disk", "reopen", "reentry"):
            with self.subTest(mode=mode), windows.Trial(13, "double-2431", 2) as trial:
                before = trial.store.load(SLOT)

                def interfere(*args):
                    draft = stage(*args)
                    if mode == "actor":
                        trial.actor.session.player_state.inventory.clear()
                    elif mode == "disk":
                        trial.store.save(SLOT, before + " ")
                    elif mode == "reopen":
                        trial.reopen()
                    else:
                        trial.open()
                    return draft

                final = _final(trial)
                with patch.object(disk, "_stage", interfere), self.assertRaises(ValueError):
                    trial.respond(final, 13, 1)
                self.assertEqual(trial.store.load(SLOT), before + " " if mode == "disk" else before)
                with self.assertRaises(ValueError):
                    trial.respond(final, 13, 1)

    def test_failed_replace_and_lost_ack_do_not_rearm_the_original_page(self):
        save = Store.save

        def lost_ack(*args):
            save(*args)
            raise OSError("lost acknowledgement")

        with windows.Trial(13, "full", 0) as trial:
            page = _final(trial)
            with patch("os.replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
                trial.respond(page, 13, 1)
            self.assertTrue(trial.reopen())
            with self.assertRaises(ValueError):
                trial.respond(page, 13, 1)
            with patch.object(Store, "save", lost_ack), self.assertRaises(OSError):
                trial.respond(_final(trial), 13, 1)
            self.assertFalse(trial.reopen())
            with self.assertRaises(ValueError):
                trial.open()
