"""Pressure every handoff response with a changed live actor and a stale window."""
from collections import Counter
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from tools import stoneage_quest_request_handoff_windows as windows

disk = windows.disk
SLOT = windows.handoff.SLOT


class HandoffReplies(TestCase):
    def test_positions_and_retry_counts(self):
        result = windows.report()
        self.assertEqual(result["counts"], dict(
            profiles=44, commits=157, unchanged=17, unchanged_pages=27, pre_commit_pages=95,
            trailing_pages=92, with_trailing=83, debits=55, debits_with_flags=49,
            two_grants=9, shared_prompts=2, fault_retries=104, second_item_failures=4))
        self.assertFalse(any(result["limits"].values()))

    def test_all_reply_offsets_reject_changed_actor_and_reloaded_page(self):
        counts = Counter()
        for name, i, step in windows.contacts():
            for j, button in enumerate(step.replies):
                with windows.Contact(name, i) as trial:
                    page = trial.open()
                    for earlier in step.replies[:j]:
                        page = trial.respond(page, step.site, earlier)
                    published = 0 <= step.commit_index < j
                    expected = trial.plan.images[i+int(published)]
                    self.assertEqual(trial.store.load(SLOT), expected)
                    player = trial.actor.session.player_state
                    player.character = replace(player.character, fields={
                        **player.character.fields, "gold": player.character.fields["gold"]+1})
                    with patch.object(disk, "_stage", side_effect=AssertionError("unexpected draft")), \
                            patch.object(type(trial.store), "save", side_effect=AssertionError("unexpected write")):
                        with self.assertRaisesRegex(ValueError, "stale confirmation"):
                            trial.respond(page, step.site, button)
                        trial.reload()
                        self.assertEqual(disk.encode(trial.actor), expected)
                        with self.assertRaises(ValueError):
                            trial.respond(page, step.site, button)
                        self.assertEqual(trial.store.load(SLOT), expected)
                    counts["unchanged" if step.commit_index < 0 else "trailing" if published else "before"] += 1
        self.assertEqual(counts, {"unchanged": 27, "trailing": 92, "before": 252})

    def test_ambiguous_keep_or_cancel_is_decided_by_the_reply(self):
        for name, site in (("origin-23", 23), ("origin-24", 24)):
            for index in (7, 8):
                with windows.Contact(name, index) as trial:
                    before = trial.plan.images[7]
                    self.assertEqual(trial.reload(), (6, 7, 8))
                    for _ in range(2):
                        page = trial.respond(trial.open(), site, 8)
                        self.assertEqual(trial.store.load(SLOT), before)
                        self.assertIsNone(trial.respond(page, site, 1))
                        self.assertEqual(trial.reload(), (6, 7, 8))
                    page = trial.respond(trial.open(), site, 4)
                    self.assertEqual(trial.store.load(SLOT), trial.plan.images[9])
                    self.assertNotEqual(trial.store.load(SLOT), before)
                    self.assertIsNone(trial.respond(page, site, 1))
                    with self.assertRaises(ValueError):
                        trial.open()

    def test_unbound_failure_selector_cannot_stand_in_for_a_reply(self):
        with windows.Trial("supplied-39", 0) as trial:
            site = trial.plan.steps[0].site
            for fault in (("factory", True), ("insert", 1.0), ["insert", 1], ("factory", 10), ("other", 1)):
                with self.assertRaises(ValueError):
                    trial.respond(trial.open(), site, 4, fault=fault)
                self.assertEqual(trial.reload(), (0,))
        for index in (0.0, True, -1, 30, 7):
            with self.assertRaises(ValueError):
                windows.Trial("origin-23", index)

    def test_recorded_offer_decline_closes_without_changing_the_slot(self):
        pages = windows.offer_pages()
        self.assertEqual(len(pages), 154)
        self.assertEqual(pages - windows.declines.confirmed(), {
            ("origin-23", 9, 0), ("origin-24", 9, 0), ("space-0", 0, 0),
            ("space-1", 0, 0), ("space-2", 0, 0), ("last-slot", 0, 1)})
        for name, i, offset in sorted(pages):
            with windows.Contact(name, i) as trial:
                step = trial.plan.steps[i]
                page = trial.open()
                for button in step.replies[:offset]:
                    page = trial.respond(page, step.site, button)
                self.assertIn(page.header, windows.declines.OFFERS)
                with patch.object(disk, "_stage", side_effect=AssertionError("decline draft")), \
                        patch.object(type(trial.store), "save", side_effect=AssertionError("decline write")):
                    self.assertIsNone(trial.respond(page, step.site, 8))
                    with self.assertRaises(ValueError):
                        trial.respond(page, step.site, 4)
                    self.assertEqual(trial.store.load(SLOT), trial.plan.images[i])
                    self.assertIn(i, trial.reload())
                windows._run(trial, i)

    def test_rejected_fault_on_decline_and_non_offer(self):
        with windows.Trial("first-four-71", 0) as trial:
            first = trial.open()
            with self.assertRaises(ValueError):
                trial.respond(first, 809, 8)
            page = trial.open()
            for button in (32, 32):
                page = trial.respond(page, 809, button)
            with self.assertRaises(ValueError):
                trial.respond(page, 809, 8, fault=("factory", 1))
            self.assertEqual(trial.reload(), (0,))

    def test_cold_lookup_all_images_does_not_pick_a_contact_or_write(self):
        profiles = sorted({n for n, _, _ in windows.contacts()})
        counts = Counter()
        for name in profiles:
            with windows.Contact(name, 0) as trial:
                plan = trial.plan
                for payload in dict.fromkeys(plan.images):
                    trial.store.save(SLOT, payload)
                    with patch.object(type(trial.store), "save", side_effect=AssertionError("lookup wrote")):
                        cold = disk.LocalFilesystemPersistenceStore(trial.store.root)
                        view = windows.checkpoint(cold, plan)
                    positions = tuple(i for i, image in enumerate(plan.images) if image == payload)
                    expected = {(i, plan.steps[i].site) for i in positions if i < len(plan.steps)}
                    self.assertEqual(view["positions"], positions)
                    self.assertEqual(view["terminal"], len(plan.steps) in positions)
                    self.assertEqual({(i, key) for key, group in view["contacts"].items()
                                      for i in group}, expected)
                    counts.update(images=1, unique=int(len(positions) == 1),
                                  sites=len(view["contacts"]), terminal=int(view["terminal"]),
                                  several_sites=int(len(view["contacts"]) > 1),
                                  terminal_only=int(not view["contacts"]))
        self.assertEqual(counts, dict(images=201, unique=189, sites=172, terminal=44,
                                      several_sites=8, terminal_only=38))

    def test_terminal_and_multiple_recorded_contacts_can_coexist(self):
        with windows.Trial("first-four-71", 0) as trial:
            windows._run(trial, 0)
            view = windows.checkpoint(trial.store, trial.plan)
            self.assertTrue(view["terminal"])
            self.assertEqual(view["contacts"], {813: (1,), 808: (2,)})
            view["contacts"].clear()
            self.assertEqual(len(windows.checkpoint(trial.store, trial.plan)["contacts"]), 2)
            with self.assertRaises(ValueError):
                windows.checkpoint(trial.store, windows.handoff._plan("second-five-71"))
