from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collection_offer_guard as offers

SLOT = offers.SLOT
disk = offers.disk
Store = disk.LocalFilesystemPersistenceStore


def _decision(trial, n, kind):
    page = trial.open()
    if n == 45 and kind != "abandon":
        page = trial.respond(page, n, 32)
    return page


def _issued(trial):
    bag = trial.actor.session.player_state.inventory
    return {k.value+5: (v.template_id.value, v.view["origin"]["step"])
            for k, v in bag.items() if v.template_id.value != 2479}


class CollectionOfferTests(unittest.TestCase):
    def test_all_recorded_contacts_and_reply_timings(self):
        counts = offers.report()["counts"]
        self.assertEqual(counts, dict(contacts=362, replies=695, accept=60, abandon=60,
                                      reoffer=30, failed=180, full=32))

    def test_accept_and_abandon_commit_at_four_only(self):
        for n, item in ((13, 2431), (45, 2764)):
            for kind in ("accept", "abandon"):
                with self.subTest(n=n, kind=kind), offers.Trial(n, kind) as trial:
                    original = trial.store.load(SLOT)
                    expected = {19: (item, 3)}
                    self.assertEqual(_issued(trial), {} if kind == "accept" else expected)
                    page = _decision(trial, n, kind)
                    self.assertEqual(page.header, (12, 234 if kind == "accept" else 232))
                    self.assertEqual(trial.store.load(SLOT), original)
                    ack = trial.respond(page, n, 4)
                    self.assertEqual(ack.header, (1, 231))
                    committed = trial.store.load(SLOT)
                    self.assertNotEqual(committed, original)
                    self.assertEqual(disk.encode(trial.actor), committed)
                    self.assertEqual(_issued(trial), expected)
                    field = trial.actor.session.player_state.character.fields["field17"]
                    self.assertEqual(field, 20 if kind == "accept" else 19)
                    with patch.object(Store, "save", side_effect=AssertionError("second save")):
                        self.assertIsNone(trial.respond(ack, n, 1))
                        with self.assertRaises(ValueError):
                            trial.respond(ack, n, 1)
                        with self.assertRaises(ValueError):
                            trial.open()
                    self.assertFalse(trial.reopen())
                    self.assertEqual(trial.store.load(SLOT), committed)

    def test_live_drift_invalidates_any_page_without_undoing_committed_items(self):
        for n in (13, 45):
            for kind in ("accept", "abandon"):
                buttons = (32, 4, 1) if n == 45 and kind == "accept" else (4, 1)
                for i, button in enumerate(buttons):
                    with self.subTest(n=n, kind=kind, i=i), offers.Trial(n, kind) as trial:
                        page = trial.open()
                        for previous in buttons[:i]:
                            page = trial.respond(page, n, previous)
                        prior = trial.store.load(SLOT)
                        trial.actor.session.player_state.inventory.clear()
                        with self.assertRaisesRegex(ValueError, "^stale collection actor$"):
                            trial.respond(page, n, button)
                        self.assertEqual(trial.store.load(SLOT), prior)
                        self.assertEqual(trial.reopen(), button != 1)
                        self.assertEqual(disk.encode(trial.actor), prior)
                        with self.assertRaises(ValueError):
                            trial.respond(page, n, button)

    def test_reoffer_keeps_old_item_and_distinct_origins(self):
        for n, item in ((13, 2431), (45, 2764)):
            with offers.Trial(n, "reoffer", (5, 19)) as trial:
                self.assertEqual(_issued(trial), {5: (item, 3)})
                ack = trial.respond(_decision(trial, n, "reoffer"), n, 4)
                self.assertFalse(trial.reopen())
                self.assertEqual(_issued(trial), {5: (item, 3), 19: (item, 7)})
                with self.assertRaises(ValueError):
                    trial.respond(ack, n, 1)
                with self.assertRaises(ValueError):
                    trial.open()

    def test_unchanged_requests_never_write_even_on_ack(self):
        for n in (13, 45):
            for kind, holes, fault in (("accept", (), None), ("reoffer", (19,), None),
                                       ("accept", (19,), "insert"), ("reoffer", (5, 19), "factory")):
                with offers.Trial(n, kind, holes, fault=fault) as trial:
                    original = trial.store.load(SLOT)
                    with patch.object(Store, "save", side_effect=AssertionError("unexpected write")):
                        result = trial.respond(_decision(trial, n, kind), n, 4)
                        if not fault:
                            result = trial.respond(result, n, 1)
                        self.assertIsNone(result)
                        self.assertTrue(trial.reopen())
                        self.assertEqual(trial.store.load(SLOT), original)

    def test_foreign_token_site_actor_store_and_disk_are_not_interchangeable(self):
        with offers.Trial(13, "accept") as trial, offers.Trial(13, "accept") as peer:
            original = trial.store.load(SLOT)
            foreign = peer.open()
            for error in ("copy", "foreign", "site", "actor", "store", "disk", "reload"):
                with self.subTest(error=error):
                    page = trial.open()
                    token = {"copy": replace(page), "foreign": foreign}.get(error, page)
                    if error in ("actor", "store"):
                        setattr(trial, error, getattr(peer, error))
                    if error == "reload":
                        trial.reopen()
                    if error == "disk":
                        trial.store.save(SLOT, original + " ")
                    with self.assertRaises(ValueError):
                        trial.respond(token, 45 if error == "site" else 13, 4)
                    with self.assertRaises(ValueError):
                        trial.respond(page, 13, 4)
                    self.assertEqual(peer.store.load(SLOT), original)
                    if error == "disk":
                        self.assertEqual(trial.store.load(SLOT), original + " ")
                        trial.store.save(SLOT, original)
                    self.assertTrue(trial.reopen())

    def test_illegal_profiles_numeric_aliases_and_changed_pending_headers(self):
        for args in ((13.0, "accept"), (13, "abandon", ()), (13, "accept", (19.0,)),
                     (13, "reoffer", (5, 8)), (45, "accept", [19]), (45, "other")):
            with self.assertRaises(ValueError):
                offers.Trial(*args)
        with offers.Trial(45, "accept") as trial:
            for site, button in ((45, 4), (45.0, 32), (45, 32.0)):
                with self.assertRaises(ValueError):
                    trial.respond(trial.open(), site, button)
            for field, value in (("header", (12.0, 234)), ("index", 45.0), ("offset", True)):
                page = _decision(trial, 45, "accept")
                object.__setattr__(page, field, value)
                with self.assertRaises(ValueError):
                    trial.respond(page, 45, 4)
            self.assertTrue(trial.reopen())

    def test_change_during_staging_and_missing_award_cannot_save(self):
        stage = disk._stage
        for mode in ("actor", "disk", "draft", "reenter"):
            with self.subTest(mode=mode), offers.Trial(45, "accept") as trial:
                old = trial.store.load(SLOT)

                def interfere(*args):
                    draft = stage(*args)
                    if mode == "actor":
                        trial.actor.session.player_state.inventory.clear()
                    elif mode == "disk":
                        trial.store.save(SLOT, old + " ")
                    elif mode == "draft":
                        draft.session.player_state.inventory.clear()
                    else:
                        trial.open()
                    return draft

                page = _decision(trial, 45, "accept")
                with patch.object(disk, "_stage", interfere), self.assertRaises(ValueError):
                    trial.respond(page, 45, 4)
                self.assertEqual(trial.store.load(SLOT), old + " " if mode == "disk" else old)

    def test_interrupted_write_and_lost_ack_settle_by_disk_bytes(self):
        save = Store.save

        def lost_ack(*args):
            save(*args)
            raise OSError("lost acknowledgement")

        with offers.Trial(13, "accept") as trial:
            with patch("os.replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
                trial.respond(trial.open(), 13, 4)
            with self.assertRaises(ValueError):
                trial.open()
            self.assertTrue(trial.reopen())
            with patch.object(Store, "save", lost_ack), self.assertRaises(OSError):
                trial.respond(trial.open(), 13, 4)
            self.assertFalse(trial.reopen())
            self.assertEqual(_issued(trial), {19: (2431, 3)})
            with self.assertRaises(ValueError):
                trial.open()

    def test_known_images_cannot_skip_or_repeat_an_offer_commit(self):
        for n in (13, 45):
            for kind in ("accept", "abandon", "reoffer"):
                with self.subTest(n=n, kind=kind), offers.Trial(n, kind, (5, 19)) as trial:
                    original = trial.store.load(SLOT)
                    store, actor = trial.store, trial.actor
                    store.save(SLOT, trial._after)
                    with self.assertRaises(ValueError):
                        trial.reopen()
                    self.assertIs(trial.store, store)
                    self.assertIs(trial.actor, actor)
                    store.save(SLOT, original)
                    self.assertTrue(trial.reopen())
                    ack = trial.respond(_decision(trial, n, kind), n, 4)
                    store, actor = trial.store, trial.actor
                    committed = store.load(SLOT)
                    store.save(SLOT, original)
                    with self.assertRaises(ValueError):
                        trial.reopen()
                    self.assertIs(trial.store, store)
                    self.assertIs(trial.actor, actor)
                    with self.assertRaises(ValueError):
                        trial.open()
                    store.save(SLOT, committed)
                    with self.assertRaises(ValueError):
                        trial.respond(ack, n, 1)
                    self.assertFalse(trial.reopen())
                    self.assertEqual(disk.encode(trial.actor), committed)
