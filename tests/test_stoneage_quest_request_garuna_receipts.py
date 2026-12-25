import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_garuna_receipts as lab


class GarunaReceiptsTests(unittest.TestCase):
    def test_all_pinned_costs_in_fresh_profiles(self):
        report = lab.lab_report()
        self.assertEqual((report["trials"], report["retried"]), (40, 8))
        self.assertEqual(report["first_attempts"], dict(committed=12, duplicate_item=2, discarded=8,
                         insufficient=8, full=4, already_held=2, ineligible=4))
        self.assertFalse(any(report["limits"].values()))
        self.assertEqual(len(set(c.profile for c in lab._cases())), 40)
        for site, tag in ((True, "exact"), (7.0, "exact"), (3, "exact"), (8, "handoff")):
            with self.assertRaises(ValueError):
                lab._case(site, tag)

    def test_charge_only_draft_never_reaches_disk_and_exact_retry_is_single_use(self):
        for site in lab.cost.PRICES:
            for failure in lab.FAILURES:
                with self.subTest(site=site, failure=failure), lab._trial(site, failure) as run:
                    initial = run.store.load(lab.SLOT)
                    draft = lab._draft(run.snapshot, run.case)
                    self.assertEqual(draft.session.player_state.character.fields["gold"], 0)
                    self.assertEqual(draft.session.player_state.inventory, run.snapshot.session.player_state.inventory)
                    token = run.quote()
                    with patch.object(lab.LocalFilesystemPersistenceStore, "save", side_effect=AssertionError):
                        self.assertEqual(run.confirm(token), "discarded")
                    self.assertEqual(run.store.load(lab.SLOT), initial)
                    retry = run.reopen()
                    self.assertEqual(lab.encode(retry.snapshot), initial)
                    self.assertEqual(retry.confirm(token, retry=True), "stale")
                    fresh = retry.quote()
                    self.assertEqual(retry.confirm(fresh, retry=True), "committed")
                    self.assertEqual(retry.confirm(fresh, retry=True), "stale")
                    done = retry.reopen()
                    self.assertIsNone(done.quote())
                    self.assertEqual(done.snapshot, lab._fixture(run.case, paid=True))

    def test_failed_replace_preserves_slot_and_retry_commits_once(self):
        for site in lab.cost.PRICES:
            with self.subTest(site=site), lab._trial(site, "extra") as run:
                path, = run.store.root.iterdir()
                raw, state = path.read_bytes(), run.snapshot
                token = run.quote()
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError) as swap:
                    self.assertEqual(run.confirm(token), "storage_failed")
                    self.assertEqual(swap.call_count, 1)
                self.assertEqual([path], list(run.store.root.iterdir()))
                self.assertEqual(path.read_bytes(), raw)
                self.assertIs(run.snapshot, state)
                self.assertEqual(run.confirm(token), "stale")
                restored = run.reopen()
                self.assertEqual(restored.confirm(restored.quote()), "committed")
                done = restored.reopen()
                self.assertEqual(done.snapshot.session.player_state.character.fields["gold"], 1)
                self.assertEqual(done.snapshot.session.world_flags, state.session.world_flags)
                self.assertEqual(done.snapshot.session.player_position, state.session.player_position)
                self.assertEqual(done.snapshot.occupancy, lab.seq.EMPTY)
                self.assertIsNone(done.quote())

    def test_insufficient_held_and_duplicate_have_different_effects(self):
        for site in lab.cost.PRICES:
            for tag in ("low", "short", "held"):
                with self.subTest(site=site, tag=tag), lab._trial(site, tag) as run:
                    before = run.snapshot
                    token = run.quote()
                    outcome = run.confirm(token)
                    duplicate = tag == "held" and site in (7, 8)
                    expected = "duplicate_item" if duplicate else "already_held" if tag == "held" else "insufficient"
                    self.assertEqual(outcome, expected)
                    self.assertEqual(run.confirm(token), "stale")
                    done = run.reopen()
                    if duplicate:
                        player = done.snapshot.session.player_state
                        self.assertEqual(player.character.fields["gold"], 0)
                        self.assertEqual(sum(i.template_id.value == run.case.item for i in player.inventory.values()), 2)
                        self.assertIsNone(done.quote())
                    else:
                        self.assertEqual(done.snapshot, before)

    def test_foreign_profile_old_copy_and_stale_quote_cannot_publish(self):
        with lab._trial(7, "exact") as first, lab._trial(8, "exact") as second:
            old = first.quote()
            self.assertEqual(first.confirm(second.quote()), "stale")
            self.assertEqual(first.confirm(old), "stale")
            token = first.quote()
            other = second.store.load(lab.SLOT)
            first.store.save(lab.SLOT, other)
            self.assertEqual(first.confirm(token), "stale")
            with self.assertRaises(ValueError):
                first.reopen()
            self.assertEqual(first.store.load(lab.SLOT), other)

    def test_incomplete_success_and_intervening_write_are_rejected(self):
        with lab._trial(7, "exact") as run:
            raw = run.store.load(lab.SLOT)
            partial = lab._draft(run.snapshot, lab._case(7, "factory"))
            with patch.object(lab, "_draft", return_value=partial):
                self.assertEqual(run.confirm(run.quote()), "discarded")
            self.assertEqual(run.store.load(lab.SLOT), raw)
            draft = lab._draft
            newer = lab.encode(lab._fixture(run.case, paid=True))

            def intervening(*args):
                run.store.save(lab.SLOT, newer)
                return draft(*args)

            with patch.object(lab, "_draft", intervening):
                self.assertEqual(run.confirm(run.quote()), "stale")
            self.assertEqual(run.store.load(lab.SLOT), newer)
            self.assertIsNone(run.reopen().quote())


if __name__ == "__main__":
    unittest.main()
