"""Exercise handoff prompts before and after the one publishable reply."""
from contextlib import contextmanager
from dataclasses import replace
import os
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_handoff_recovery as handoff
from tools import stoneage_quest_request_handoff_windows as windows


disk = handoff.disk
Store = disk.LocalFilesystemPersistenceStore
SLOT = handoff.SLOT


@contextmanager
def _read_only():
    with patch.object(disk, "_stage", side_effect=AssertionError("unexpected handoff draft")), \
            patch.object(Store, "save", side_effect=AssertionError("unexpected handoff write")):
        yield


def _ready(trial, index):
    step = trial.plan.steps[index]
    page = trial.open()
    for reply in step.replies[:step.commit_index]:
        page = trial.respond(page, step.site, reply)
    return page


class HandoffWindowTests(unittest.TestCase):
    def test_three_identical_receipt_headers_then_close_without_another_grant(self):
        with windows.Trial("supplied-39", 0) as trial:
            page = trial.respond(trial.open(), 2, 4)
            committed = trial.plan.images[1]
            self.assertEqual(trial.store.load(SLOT), committed)
            self.assertEqual(disk.encode(trial.actor), committed)
            bag = trial.actor.session.player_state.inventory
            self.assertEqual(bag[disk.seq._slot(6)].template_id.value, 2699)
            with _read_only():
                for offset in (1, 2, 3):
                    self.assertEqual((page.offset, page.header), (offset, (32, 238)))
                    page = trial.respond(page, 2, 32)
                self.assertEqual(page.header, (1, 238))
                self.assertIsNone(trial.respond(page, 2, 1))
                self.assertEqual(trial.reload(), (1,))
                self.assertEqual(trial.store.load(SLOT), committed)

    def test_bad_or_interrupted_acknowledgment_cannot_undo_or_repeat_a_commit(self):
        for case in ("wrong_button", "copy", "reload", "live_change"):
            with self.subTest(case=case), windows.Trial("field-1", 0) as trial:
                receipt = trial.respond(trial.open(), 22, 4)
                self.assertEqual(receipt.header, (1, 231))
                with _read_only():
                    if case == "reload":
                        trial.reload()
                    if case == "live_change":
                        trial.actor.session.player_state.inventory.clear()
                    token = replace(receipt) if case == "copy" else receipt
                    with self.assertRaises(ValueError):
                        trial.respond(token, 22, True if case == "wrong_button" else 1)
                    with self.assertRaises(ValueError):
                        trial.respond(receipt, 22, 1)
                    self.assertEqual(trial.reload(), (1,))
                    with self.assertRaises(ValueError):
                        trial.open()
                    self.assertEqual(disk.encode(trial.actor), trial.plan.images[1])
                    self.assertEqual(trial.store.load(SLOT), trial.plan.images[1])

    def test_live_character_drift_blocks_draft_and_reload_starts_at_the_offer(self):
        for field in ("gold", "level", "field17"):
            with self.subTest(field=field), windows.Trial("supplied-39", 1) as trial:
                before = trial.plan.images[1]
                page = _ready(trial, 1)
                self.assertEqual(page.offset, 3)
                player = trial.actor.session.player_state
                fields = dict(player.character.fields)
                fields[field] += 1
                player.character = replace(player.character, fields=fields)
                with _read_only():
                    with self.assertRaises(ValueError):
                        trial.respond(page, 1, 1)
                    self.assertEqual(trial.store.load(SLOT), before)
                    self.assertEqual(trial.reload(), (1,))
                    with self.assertRaises(ValueError):
                        trial.respond(page, 1, 1)
                    fresh = trial.open()
                    self.assertEqual((fresh.offset, fresh.header), (0, (12, 235)))
                for reply in (4, 32, 32, 1):
                    fresh = trial.respond(fresh, 1, reply)
                self.assertIsNone(fresh)
                self.assertEqual(trial.store.load(SLOT), trial.plan.images[2])

    def test_same_actor_data_cannot_redirect_a_pending_handoff(self):
        for swap in ("actor", "store", "foreign_page", "foreign_disk"):
            peer_name = "field-8" if swap.startswith("foreign") else "field-1"
            with self.subTest(swap=swap), windows.Trial("field-1", 1) as trial, \
                    windows.Trial(peer_name, 1) as peer:
                page = _ready(trial, 1)
                original = trial.store
                self.assertEqual(trial.actor.session.player_state, peer.actor.session.player_state)
                if swap == "foreign_page":
                    page = _ready(peer, 1)
                elif swap == "foreign_disk":
                    original.save(SLOT, peer.store.load(SLOT))
                else:
                    self.assertEqual(disk.encode(trial.actor), disk.encode(peer.actor))
                    setattr(trial, swap, getattr(peer, swap))
                saved = original.load(SLOT)
                with _read_only(), self.assertRaises(ValueError):
                    trial.respond(page, 21, 1)
                self.assertEqual(original.load(SLOT), saved)
                self.assertEqual(peer.store.load(SLOT), peer.plan.images[1])

    def test_recipient_is_checked_again_after_a_valid_draft(self):
        stage = disk._stage
        for change in ("replace", "reload"):
            with self.subTest(change=change), windows.Trial("field-1", 1) as trial:
                before = trial.plan.images[1]
                page = _ready(trial, 1)
                original = trial.actor

                def swap_recipient(*args):
                    draft = stage(*args)
                    if change == "reload":
                        trial.reload()
                    else:
                        trial.actor = disk.seq._decode(trial.plan.profile, before)
                    return draft

                with patch.object(disk, "_stage", side_effect=swap_recipient) as staged, \
                        patch.object(Store, "save", side_effect=AssertionError("redirected grant")):
                    with self.assertRaises(ValueError):
                        trial.respond(page, 21, 1)
                    staged.assert_called_once()
                self.assertIsNot(trial.actor, original)
                self.assertEqual(disk.encode(trial.actor), before)
                self.assertEqual(trial.store.load(SLOT), before)
                self.assertEqual(trial.reload(), (1,))

    def test_second_grant_missing_in_full_bag_draft_requires_fresh_confirmation(self):
        stage = disk._stage

        def lose_last(*args):
            draft = stage(*args)
            del draft.session.player_state.inventory[disk.seq._slot(19)]
            return draft

        with windows.Trial("loaded-13", 3) as trial:
            page = _ready(trial, 3)
            with patch.object(disk, "_stage", lose_last), \
                    patch.object(Store, "save", side_effect=AssertionError("partial save")):
                with self.assertRaises(ValueError):
                    trial.respond(page, 12, 1)
            self.assertEqual(trial.store.load(SLOT), trial.plan.images[3])
            self.assertEqual(trial.reload(), (3,))
            with _read_only(), self.assertRaises(ValueError):
                trial.respond(page, 12, 1)
            with patch.object(Store, "save", autospec=True, side_effect=Store.save) as save:
                self.assertIsNone(trial.respond(_ready(trial, 3), 12, 1))
                save.assert_called_once_with(trial.store, SLOT, trial.plan.images[4])
            self.assertEqual(trial.reload(), (4,))
            bag = trial.actor.session.player_state.inventory
            self.assertEqual([bag[disk.seq._slot(i)].template_id.value for i in range(5, 20)],
                             [2479]*13 + [2419, 2420])

    def test_shared_positions_keep_the_unchanged_contact_out_of_the_writer(self):
        for name, index in (("declined-10", 4), ("loaded-13", 6), ("field-1", False), ("field-1", 1.0)):
            with self.subTest(name=name, index=index), _read_only(), self.assertRaises(ValueError):
                windows.Trial(name, index)
        for name, before, after in (("declined-10", (4, 5), (6,)), ("loaded-13", (5,), (6, 7))):
            with self.subTest(name=name), windows.Trial(name, 5) as trial:
                self.assertEqual(trial.reload(), before)
                page = _ready(trial, 5)
                self.assertEqual(page.index, 5)
                self.assertIsNone(trial.respond(page, trial.plan.steps[5].site, 1))
                self.assertEqual(trial.reload(), after)
                with _read_only(), self.assertRaises(ValueError):
                    trial.open()

    def test_unexpected_valid_image_never_replaces_actor_during_confirmation(self):
        for phase in ("write", "readback"):
            with self.subTest(phase=phase), windows.Trial("field-1", 0) as trial:
                page = trial.open()
                actor = trial.actor
                other = trial.plan.images[2]
                save, load = Store.save, Store.load
                published = False

                def persist(store, slot, payload):
                    nonlocal published
                    save(store, slot, other if phase == "write" else payload)
                    published = True

                def read(store, slot):
                    nonlocal published
                    raw = load(store, slot)
                    if published and phase == "readback":
                        # Change the next read after the writer saw the correct result.
                        save(store, slot, other)
                        published = False
                    return raw

                with patch.object(Store, "save", persist), patch.object(Store, "load", read), \
                        self.assertRaises(ValueError):
                    trial.respond(page, 22, 4)
                self.assertIs(trial.actor, actor)
                self.assertEqual(disk.encode(actor), trial.plan.images[0])
                self.assertEqual(trial.store.load(SLOT), other)
                with _read_only(), self.assertRaises(ValueError):
                    trial.respond(page, 22, 4)

    def test_replace_error_retries_only_if_the_old_image_remains(self):
        publish = os.replace
        for replaced in (False, True):
            def interrupt(source, destination):
                if replaced:
                    publish(source, destination)
                raise OSError("interrupted exchange")

            with self.subTest(replaced=replaced), windows.Trial("field-1", 0) as trial:
                page = trial.open()
                with patch.object(os, "replace", interrupt), self.assertRaises(OSError):
                    trial.respond(page, 22, 4)
                self.assertFalse(list(trial.store.root.glob("*.tmp")))
                with _read_only():
                    self.assertEqual(trial.reload(), (int(replaced),))
                    self.assertEqual(disk.encode(trial.actor), trial.plan.images[int(replaced)])
                    with self.assertRaises(ValueError):
                        trial.respond(page, 22, 4)
                    if replaced:
                        with self.assertRaises(ValueError):
                            trial.open()
                if not replaced:
                    receipt = trial.respond(trial.open(), 22, 4)
                    self.assertIsNone(trial.respond(receipt, 22, 1))
                self.assertEqual(trial.store.load(SLOT), trial.plan.images[1])

    def test_retake_in_one_slot_distinguishes_retained_and_reissued_copies(self):
        def inventory(trial):
            items = trial.actor.session.player_state.inventory
            return {k.value+5: (v.template_id.value, v.view["origin"]["step"])
                    for k, v in items.items()}

        for n in (23, 24):
            with self.subTest(site=n), windows.Sequence(f"origin-{n}") as trial:
                path = trial.store.root
                for i, step in enumerate(trial.plan.steps[:8]):
                    page = trial.open_at(step.site)
                    for reply in step.replies:
                        page = trial.respond(page, step.site, reply)
                    self.assertIsNone(page)
                    self.assertIn(i+1, trial.reload())
                self.assertEqual(trial.reload(), (6, 7, 8))
                original = {5: (2414, 1), 6: (1206, 6)}
                self.assertEqual(inventory(trial), original)
                page = trial.open_at(n)
                self.assertEqual(page.header, (12, 232))
                with self.assertRaises(ValueError):
                    trial.open_at(47-n)
                receipt = trial.respond(page, n, 4)
                self.assertEqual(trial.reload(), (9,))
                after = original.copy() if n == 23 else {6: (1206, 6)}
                self.assertEqual(inventory(trial), after)
                self.assertEqual(trial.actor.session.player_state.character.fields["field17"], 19)
                with _read_only():
                    with self.assertRaises(ValueError):
                        trial.respond(receipt, n, 1)
                    with self.assertRaises(ValueError):
                        trial.open_at(47-n)
                    offer = trial.open_at(n)
                    self.assertEqual(offer.header, (12, 234))
                    self.assertIsNone(trial.respond(offer, n, 8))
                    self.assertEqual(trial.reload(), (9,))
                ack = trial.respond(trial.open_at(n), n, 4)
                self.assertIsNone(trial.respond(ack, n, 1))
                self.assertEqual(trial.reload(), (10,))
                after[7 if n == 23 else 5] = (2414, 10)
                self.assertEqual(inventory(trial), after)
                self.assertEqual(trial.store.root, path)
                with self.assertRaises(ValueError):
                    trial.open_at(n)

    def test_decline_cannot_be_redirected_by_changing_the_live_site(self):
        for n in (23, 24):
            for i in (7, 8, 9):
                with self.subTest(site=n, index=i), windows.Contact(f"origin-{n}", i) as trial:
                    page = trial.open()
                    trial._site = 47-n
                    with _read_only(), self.assertRaises(ValueError):
                        trial.respond(page, 47-n, 4)
                    self.assertEqual(trial.store.load(SLOT), trial.plan.images[i])

    def test_a_cold_image_match_does_not_authorize_a_live_jump_or_rewind(self):
        for name, index in (("origin-23", 7), ("origin-24", 8), ("cancelled-11", 4)):
            with self.subTest(name=name), windows.Contact(name, index) as trial:
                site = trial.plan.steps[index].site
                before = trial.store.load(SLOT)
                target = 5 if site == 10 else 9
                after = trial.plan.images[target]
                for current, other in ((before, after), (after, before)):
                    if current == after:
                        trial.respond(trial.open(), site, 4)
                    actor = trial.actor
                    trial.store.save(SLOT, other)
                    with _read_only():
                        self.assertTrue(windows.checkpoint(trial.store, trial.plan)["positions"])
                        with self.assertRaisesRegex(ValueError, "rewound or unrelated"):
                            trial.reload()
                        self.assertIs(trial.actor, actor)
                        with self.assertRaises(ValueError):
                            trial.open()
                    trial.store.save(SLOT, current)
                    trial.reload()
                with self.assertRaises(ValueError):
                    trial.open()

    def test_reentrant_read_cannot_settle_a_write_before_replace_returns(self):
        with windows.Sequence("origin-23") as trial:
            save = Store.save
            def reenter(store, slot, payload):
                with self.assertRaisesRegex(ValueError, "reload during"):
                    trial.reload()
                save(store, slot, payload)
                with self.assertRaisesRegex(ValueError, "reload during"):
                    trial.reload()

            with patch.object(Store, "save", reenter):
                trial.respond(trial.open_at(23), 23, 4)
            self.assertEqual(trial.reload(), (1,))
            trial.store.save(SLOT, trial.plan.images[0])
            with self.assertRaisesRegex(ValueError, "rewound"):
                trial.reload()

    def test_interrupted_write_cannot_recover_an_unattempted_step(self):
        with windows.Sequence("origin-23") as trial:
            page = trial.open_at(23)
            with patch.object(Store, "save", side_effect=OSError), self.assertRaises(OSError):
                trial.respond(page, 23, 4)
            with self.assertRaisesRegex(ValueError, "reload unconfirmed"):
                trial.open_at(23)
            trial.store.save(SLOT, trial.plan.images[2])
            with self.assertRaises(ValueError):
                trial.reload()
            trial.store.save(SLOT, trial.plan.images[0])
            self.assertEqual(trial.reload(), (0,))
            trial.respond(trial.open_at(23), 23, 4)
            self.assertEqual(trial.reload(), (1,))
