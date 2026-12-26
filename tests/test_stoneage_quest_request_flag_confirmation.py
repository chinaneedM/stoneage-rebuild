"""Prompt identity and live recipient checks for the two supplied event 71 inputs."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_flag_confirmation as lab


disk = lab.handoff.disk
Store = disk.LocalFilesystemPersistenceStore
SLOT = lab.handoff.SLOT
FIRST, SECOND = lab.split.FIRST, lab.split.SECOND


def _confirm(trial):
    step = trial.plan.steps[0]
    page = trial.open()
    for button in step.replies[:-1]:
        page = trial.respond(page, step.site, button)
    return page


class FlagConfirmationTests(unittest.TestCase):
    def _reject(self, trial, page, site, button):
        raw = trial.store.load(SLOT)
        with patch.object(disk, "_stage", side_effect=AssertionError("unexpected draft")), \
                patch.object(Store, "save", side_effect=AssertionError("unexpected write")):
            with self.assertRaises(ValueError):
                trial.respond(page, site, button)
        self.assertEqual(trial.store.load(SLOT), raw)

    def test_only_final_reply_writes_and_neither_revisit_reopens_the_exchange(self):
        for name, site, replies in ((FIRST, 809, (32, 32, 4, 1)), (SECOND, 807, (4, 1))):
            with self.subTest(name=name), lab.Trial(name) as trial:
                before, after = trial.plan.images[:2]
                with patch.object(Store, "save", autospec=True, side_effect=Store.save) as save:
                    page = trial.open()
                    for offset, button in enumerate(replies):
                        self.assertIs(type(page), disk._Page)
                        self.assertEqual((page.offset, page.header), (offset, trial.plan.steps[0].headers[offset]))
                        self.assertEqual(trial.store.load(SLOT), before)
                        save.assert_not_called()
                        previous = page
                        page = trial.respond(page, site, button)
                    self.assertIsNone(page)
                    save.assert_called_once_with(trial.store, SLOT, after)
                self.assertEqual(lab.handoff._read(trial.store, trial.plan), (1, 2, 3))
                self._reject(trial, previous, site, 1)
                trial.reload()
                self.assertEqual(disk.encode(trial.actor), after)
                with self.assertRaises(ValueError):
                    trial.open()
                self.assertEqual(trial.store.load(SLOT), after)

    def test_another_owner_revisit_or_mistyped_button_spends_the_prompt(self):
        for name, site, foreign in ((FIRST, 809, 807), (SECOND, 807, 809)):
            revisit = lab.split.SITES[name][-1]
            for owner, button in ((foreign, 1), (revisit, 1), (float(site), 1), (str(site), 1),
                                  (site, True), (site, 1.0), (site, 4), (site, 8), (site, None)):
                with self.subTest(name=name, owner=owner, button=button), lab.Trial(name) as trial:
                    page = _confirm(trial)
                    self._reject(trial, page, owner, button)
                    self._reject(trial, page, site, 1)

    def test_numeric_aliases_in_the_actual_pending_page_are_rejected(self):
        for field, value in (("index", False), ("offset", True), ("offset", 1.0),
                             ("header", (True, 430)), ("header", (1, 430.0))):
            with self.subTest(field=field, value=value), lab.Trial(SECOND) as trial:
                page = _confirm(trial)
                # Corrupt the issued token itself so identity alone cannot reject it.
                object.__setattr__(page, field, value)
                self._reject(trial, page, 807, 1)

    def test_only_the_offer_can_be_cancelled_without_an_exchange(self):
        with lab.Trial(FIRST) as trial:
            self._reject(trial, trial.open(), 809, 8)
        for name, site in ((FIRST, 809), (SECOND, 807)):
            with self.subTest(name=name), lab.Trial(name) as trial:
                page = trial.open()
                with self.assertRaises(ValueError):
                    trial.open()
                if name == FIRST:
                    page = trial.respond(page, site, 32)
                    page = trial.respond(page, site, 32)
                self.assertEqual(page.header, (12, 235))
                with patch.object(disk, "_stage", side_effect=AssertionError("draft on cancel")), \
                        patch.object(Store, "save", side_effect=AssertionError("write on cancel")):
                    self.assertIsNone(trial.respond(page, site, 8))
                self._reject(trial, page, site, 4)
                self.assertEqual(trial.reload(), (0,))

    def test_matching_headers_and_page_copies_do_not_authorize_a_reply(self):
        with lab.Trial(FIRST) as trial:
            first = trial.open()
            second = trial.respond(first, 809, 32)
            self.assertEqual(first.header, second.header)
            self.assertIsNot(first, second)
            self._reject(trial, first, 809, 32)
        with lab.Trial(SECOND) as peer:
            foreign = _confirm(peer)
            for kind in ("copy", "foreign", "missing", "reload"):
                with self.subTest(kind=kind), lab.Trial(SECOND) as trial:
                    page = _confirm(trial)
                    if kind == "reload":
                        trial.reload()
                    token = {"copy": replace(page), "foreign": foreign, "missing": None, "reload": page}[kind]
                    self._reject(trial, token, 807, 1)

    def test_same_bytes_cannot_redirect_a_pending_grant(self):
        for attribute in ("actor", "store", "plan"):
            with self.subTest(attribute=attribute), lab.Trial(FIRST) as trial, lab.Trial(FIRST) as peer:
                page = _confirm(trial)
                original = trial.store
                self.assertNotEqual(original.root, peer.store.root)
                self.assertIsNot(trial.actor, peer.actor)
                self.assertEqual(disk.encode(trial.actor), disk.encode(peer.actor))
                replacement = replace(peer.plan) if attribute == "plan" else getattr(peer, attribute)
                setattr(trial, attribute, replacement)
                self._reject(trial, page, 809, 1)
                for store in (original, peer.store):
                    self.assertEqual(store.load(SLOT), trial.plan.images[0])

    def test_same_template_with_changed_live_origin_is_not_the_promised_item(self):
        with lab.Trial(SECOND) as trial:
            page = _confirm(trial)
            inventory = trial.actor.session.player_state.inventory
            inventory[disk.seq._slot(5)].view["origin"]["step"] = 1
            self.assertNotEqual(disk.encode(trial.actor), trial.plan.images[0])
            self._reject(trial, page, 807, 1)
            with self.assertRaises(ValueError):
                trial.open()
            trial.reload()
            self.assertEqual(disk.encode(trial.actor), trial.plan.images[0])
            self._reject(trial, page, 807, 1)

    def test_foreign_or_already_advanced_disk_wins_over_a_live_prompt(self):
        other = lab.handoff._plan(FIRST)
        current = lab.handoff._plan(SECOND)
        for replacement in (other.images[0], current.images[1], current.images[0] + "\n"):
            with lab.Trial(SECOND) as trial:
                page = _confirm(trial)
                trial.store.save(SLOT, replacement)
                self._reject(trial, page, 807, 1)
                self.assertEqual(trial.store.load(SLOT), replacement)

    def test_continuous_variant_keeps_sparse_slots_and_origin(self):
        with lab.Trial(lab.CONTINUOUS, 2) as trial:
            self.assertEqual(trial.reload(), (1, 2))
            self.assertEqual(trial.plan.steps[2].cleared, (9, 10, 11, 12, 5))
            bag = trial.actor.session.player_state.inventory
            self.assertEqual(bag[disk.seq._slot(5)].view["origin"]["step"], 1)
            page = trial.respond(trial.open(), 807, 4)
            bag[disk.seq._slot(5)].view["origin"]["step"] = 0
            self._reject(trial, page, 807, 1)
            trial.reload()
            page = trial.respond(trial.open(), 807, 4)
            self.assertIsNone(trial.respond(page, 807, 1))
            self.assertEqual(trial.reload(), (3, 4, 5))
            inventory = trial.actor.session.player_state.inventory
            self.assertEqual(inventory[disk.seq._slot(5)].view["origin"]["step"], 3)
            self.assertEqual(trial.store.load(SLOT), trial.plan.images[3])

    def test_same_site_and_header_cannot_swap_supplied_and_continuous(self):
        with lab.Trial(lab.CONTINUOUS) as trial, lab.Trial(FIRST) as other:
            page = _confirm(other)
            self.assertEqual(_confirm(trial).header, page.header)
            self._reject(trial, page, 809, 1)
            self.assertEqual(trial.reload(), (0,))
        for name, index in ((lab.CONTINUOUS, False), (lab.CONTINUOUS, 1),
                            (lab.CONTINUOUS, 5), (SECOND, 2)):
            with self.assertRaises(ValueError):
                lab.Trial(name, index)
