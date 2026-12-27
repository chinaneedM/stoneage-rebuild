from unittest import TestCase
from unittest.mock import patch

from tools import stoneage_quest_request_collection_session as sessions


def bag(trial):
    return {k.value+5: (v.template_id.value, v.view["origin"]["step"])
            for k, v in trial.actor.session.player_state.inventory.items() if v.template_id.value != 2479}


def confirm(trial, n, kind, fault=None):
    page = trial.open(kind, fault=fault)
    if n == 45 and kind != "abandon":
        page = trial.respond(page, n, 32)
    return trial.respond(page, n, 4)


class CollectionSessionTests(TestCase):
    def test_continuous_slots_replay_all_existing_contacts_without_reseeding(self):
        store = sessions.disk.LocalFilesystemPersistenceStore
        with patch.object(store, "save", autospec=True, side_effect=store.save) as save:
            report = sessions.report()
        self.assertEqual(report["slots"], 62)
        self.assertEqual(report["counts"]["replies"], 695)
        self.assertEqual(save.call_count, 62 + 150)
        self.assertFalse(any(report["limits"].values()))

    def test_lost_ack_at_each_step_never_authorizes_a_second_copy_of_that_grant(self):
        for n, item in ((13, 2431), (45, 2764)):
            with sessions.Session(n, (5, 19)) as trial:
                path = trial.store.root
                for kind in ("accept", "abandon", "reoffer"):
                    ack = confirm(trial, n, kind)
                    with self.assertRaises(ValueError):
                        trial.open(kind)
                    trial.reopen()
                    self.assertEqual(trial.store.root, path)
                    with self.assertRaises(ValueError):
                        trial.respond(ack, n, 1)
                    with self.assertRaises(ValueError):
                        trial.open(kind)
                    expected = {5: (item, 3)}
                    if kind == "reoffer":
                        expected[19] = item, 7
                    self.assertEqual(bag(trial), expected)
                self.assertEqual(trial.available(), ())

    def test_no_resume_before_confirm_and_no_splice_to_another_session(self):
        with sessions.Session(13, (19,)) as trial, sessions.Session(13, (18,)) as other:
            initial = trial.store.load(sessions.SLOT)
            page = trial.open("accept")
            trial.reopen()
            with self.assertRaises(ValueError):
                trial.respond(page, 13, 4)
            self.assertEqual(initial, trial.store.load(sessions.SLOT))
            with self.assertRaises(ValueError):
                trial.open("abandon")
            trial.store.save(sessions.SLOT, other.store.load(sessions.SLOT))
            with self.assertRaises(ValueError):
                trial.reopen()
            with self.assertRaises(ValueError):
                trial.open("accept")

    def test_reoffer_drift_on_either_side_of_confirmation_keeps_the_right_checkpoint(self):
        for after in (False, True):
            with sessions.Session(45, (18, 19)) as trial:
                for kind in ("accept", "abandon"):
                    trial.respond(confirm(trial, 45, kind), 45, 1)
                page = trial.respond(trial.open("reoffer"), 45, 32)
                if after:
                    page = trial.respond(page, 45, 4)
                saved = trial.store.load(sessions.SLOT)
                trial.actor.session.player_state.inventory.clear()
                with self.assertRaisesRegex(ValueError, "stale collection actor"):
                    trial.respond(page, 45, 1 if after else 4)
                self.assertEqual(trial.store.load(sessions.SLOT), saved)
                trial.reopen()
                self.assertEqual(len(bag(trial)), 2 if after else 1)
                self.assertIn(18, bag(trial))
                self.assertEqual(bool(trial.available()), not after)

    def test_no_space_no_update_and_no_fault_branch_if_full(self):
        with sessions.Session(13, (19,)) as trial:
            for kind in ("accept", "abandon"):
                trial.respond(confirm(trial, 13, kind), 13, 1)
            before = trial.store.load(sessions.SLOT)
            with self.assertRaises(ValueError):
                trial.open("reoffer", fault="factory")
            for _ in range(2):
                trial.respond(confirm(trial, 13, "reoffer"), 13, 1)
                self.assertEqual(trial.store.load(sessions.SLOT), before)
                self.assertEqual(trial.reopen(), (("reoffer", None),))

    def test_lost_write_receipt_advances_by_disk_image_after_reopen(self):
        store = sessions.disk.LocalFilesystemPersistenceStore
        save = store.save

        def lose_ack(*args):
            save(*args)
            raise OSError("unacknowledged")

        with sessions.Session(13, (5, 19)) as trial:
            with patch.object(store, "save", lose_ack), self.assertRaises(OSError):
                confirm(trial, 13, "accept")
            with self.assertRaises(ValueError):
                trial.open("accept")
            self.assertEqual(trial.reopen(), (("abandon", None),))
            self.assertEqual(bag(trial), {5: (2431, 3)})

    def test_reopening_an_earlier_valid_session_image_cannot_repeat_a_contact(self):
        for n in (13, 45):
            with self.subTest(n=n), sessions.Session(n, (5, 19)) as trial:
                history = []
                for kind in ("accept", "abandon", "reoffer"):
                    history.append(trial.store.load(sessions.SLOT))
                    trial.respond(confirm(trial, n, kind), n, 1)
                    available = trial.reopen()
                    current = trial.store.load(sessions.SLOT)
                    for previous in history:
                        trial.store.save(sessions.SLOT, previous)
                        with self.assertRaises(ValueError):
                            trial.reopen()
                        with self.assertRaises(ValueError):
                            trial.available()
                        self.assertEqual(sessions.disk.encode(trial.actor), current)
                    trial.store.save(sessions.SLOT, current)
                    self.assertEqual(trial.reopen(), available)
                self.assertEqual(trial.available(), ())
