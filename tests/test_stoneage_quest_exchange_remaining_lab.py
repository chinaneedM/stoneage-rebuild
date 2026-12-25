"""Boundary checks for the separately indexed disposable exchange trials."""
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_lab as lab
from tools import stoneage_quest_exchange_remaining_lab as remaining
from tools.stoneage_local_runtime_save import encode_local_runtime_save
from tools.stoneage_quest_exchange_reconcile import REPLAY, sample_index
from tools.stoneage_quest_exchange_sites import audit_sites


class RemainingLab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs, _ = remaining._catalogue()
        cls.sink = {word: n for n, (s, word) in enumerate(cls.pairs)
                    if s.path == remaining.SINK and s.ids == (2708,)}
        cls.plain = next(n for n, (_, word) in enumerate(cls.pairs) if word == 0)

    def test_whole_verified_population(self):
        old = sample_index()
        legacy = next(s for s in old.values() if s.decision == REPLAY)
        summary = remaining.run()
        self.assertEqual(json.loads(json.dumps(summary)), summary)
        self.assertEqual(summary, dict(replayed=31, cancelled=31, stale_after_reload=31, keyword_bound=6))
        self.assertEqual(len(self.pairs), summary["replayed"])
        self.assertEqual(len(old), 435)
        self.assertIs(old, sample_index())
        self.assertTrue(all((s.site.key, s.ids) not in old for s, _ in self.pairs))
        self.assertEqual(lab.replay(legacy), "replayed")
        self.assertEqual(set(self.sink), {1, 2, 3})
        self.assertEqual({s.path for s, _ in self.pairs}, {
            "jaruga/event/20700_1", "sainasu/event/10900_1", remaining.SINK,
            *(f"chatroom/ticket{i}012" for i in range(1, 5)),
        })

    def test_no_sample_injection_or_implicit_keyword(self):
        index = self.sink[1]
        sample, _ = self.pairs[index]
        forged = replace(sample, outcome=replace(sample.outcome, requested=(2710,)))
        with patch.object(lab.LocalFilesystemPersistenceStore, "save") as save:
            for value in (sample, forged):
                with self.assertRaises(ValueError):
                    lab.Trial(value)
            for bad in (sample, forged, -1, True, 0.0, len(self.pairs)):
                with self.assertRaises(ValueError):
                    lab.Trial.for_remaining(bad, keyword_index=1)
            with self.assertRaises(ValueError):
                lab.Trial.for_remaining(index)
            for wrong in (2, 3, 1.0, True, None):
                with self.assertRaises(ValueError):
                    lab.Trial.for_remaining(index, keyword_index=wrong)
            with self.assertRaises(ValueError):
                lab.Trial.for_remaining(self.plain, keyword_index=False)
            save.assert_not_called()

    def test_keyword_type_and_presence_checked_at_both_replies(self):
        for index, keyword, wrong in ((self.sink[1], 1, (True, 1.0, None, "1")),
                                      (self.plain, 0, (False, 0.0, None, "0"))):
            with lab.Trial.for_remaining(index, keyword_index=keyword) as trial:
                key = trial.sample.site.key
                for value in wrong:
                    with self.subTest(keyword=keyword, value=value):
                        self.assertEqual(trial.open(key, keyword_index=value), "stale")
                        first = trial.open(key, keyword_index=keyword)
                        self.assertEqual(trial.respond(key, first, 4, keyword_index=value), "stale")
                        first = trial.open(key, keyword_index=keyword)
                        last = trial.respond(key, first, 4, keyword_index=keyword)
                        self.assertEqual(trial.respond(key, last, 1, keyword_index=value), "stale")
                        self.assertIsNone(trial.pending)
                if keyword:
                    first = trial.open(key, keyword_index=keyword)
                    last = trial.respond(key, first, 4, keyword_index=keyword)
                    self.assertEqual(trial.respond(key, last, 1), "stale")
                    self.assertIsNone(trial.pending)
                self.assertEqual(trial.store.load(lab.SLOT), trial.initial)

    def test_scope_rejects_unverified_effects_and_sites(self):
        sites = audit_sites()
        sample, _ = self.pairs[self.sink[1]]
        for row in (replace(sample.outcome, requested=(2710,)), replace(sample.outcome, grant=0),
                    replace(sample.outcome, cleared=()), replace(sample.outcome, inserted=(6,)),
                    replace(sample.outcome, ordinal=2)):
            with self.assertRaises(ValueError):
                remaining._check(replace(sample, outcome=row), 1, sites)
        for wrong in (replace(sample, ids=(2709,)), replace(sample, site=replace(sample.site, x=0)),
                      replace(sample, path="poru/boy05")):
            with self.assertRaises(ValueError):
                remaining._check(wrong, 1, sites)

    def test_same_bag_and_site_cannot_share_confirmations(self):
        with (lab.Trial.for_remaining(self.sink[1], keyword_index=1) as left,
              lab.Trial.for_remaining(self.sink[2], keyword_index=2) as right):
            key = left.sample.site.key
            self.assertEqual(left.initial, right.initial)
            self.assertNotEqual(left.store.root, right.store.root)
            self.assertEqual(left.open(key), "stale")
            first = left.open(key, keyword_index=1)
            self.assertEqual(left.respond(key, first, 4), "stale")
            left_last = left.respond(key, left.open(key, keyword_index=1), 4, keyword_index=1)
            right_last = right.respond(key, right.open(key, keyword_index=2), 4, keyword_index=2)
            self.assertEqual(left.respond(key, right_last, 1, keyword_index=1), "stale")
            self.assertEqual(left.respond(key, left_last, 1, keyword_index=1), "stale")
            self.assertEqual(right.respond(key, right_last, 1, keyword_index=2), "replayed")
            right.reload()
            self.assertEqual(right.snapshot.session.player_state.inventory[lab.InventorySlot(0)].template_id.value,
                             2710)
            self.assertEqual(left.store.load(lab.SLOT), left.initial)
            left.store.save(lab.SLOT, right.store.load(lab.SLOT))
            left.reload()
            self.assertEqual(left.open(key, keyword_index=1), "stale")
        self.assertFalse(left.store.root.exists() or right.store.root.exists())

    def test_currency_drift_and_replace_failure_invalidate_confirmation(self):
        with lab.Trial.for_remaining(self.plain) as trial:
            key = trial.sample.site.key
            last = trial.respond(key, trial.open(key), 4)
            player = trial.snapshot.session.player_state
            player.character = lab.PlayerState({"level": 1, "gold": 98})
            self.assertEqual(trial.respond(key, last, 1), "stale")
            self.assertEqual(trial.store.load(lab.SLOT), trial.initial)
            trial.reload()
            last = trial.respond(key, trial.open(key), 4)
            with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                with self.assertRaises(OSError):
                    trial.respond(key, last, 1)
            self.assertEqual(encode_local_runtime_save(trial.snapshot), trial.initial)
            self.assertEqual(trial.store.load(lab.SLOT), trial.initial)
            self.assertEqual(len(list(trial.store.root.iterdir())), 1)
            self.assertEqual(trial.respond(key, last, 1), "stale")


if __name__ == "__main__":
    unittest.main()
