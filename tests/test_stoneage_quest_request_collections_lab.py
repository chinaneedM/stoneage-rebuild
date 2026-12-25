from collections import Counter
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_collections_lab as lab

seq, travel = lab.seq, lab.travel


def _finish(trial):
    path = trial.leg.path
    page = trial.open(path)
    for button in trial.leg.replies:
        page = trial.respond(path, page, button)
    return page


class CollectionsLab(unittest.TestCase):
    def test_all_isolated_profiles(self):
        report = lab.lab_report()
        self.assertEqual(report["subsets"], dict(kept=38, replacement=7, independent=2, stopped=1))
        expected = Counter(report["subsets"]) + Counter(request=2, missing_reward=6, stopped=2)
        self.assertEqual(Counter(report["profiles"].values()), expected)
        self.assertEqual((report["writes"], report["rejected"]), (11, 9))
        self.assertFalse(any(report["limits"].values()))
        for pair in ((True, 1), (13, False), (13, 16), (45, -1), (45, 32), (45, "31"), (13, "held")):
            with self.assertRaises(ValueError):
                lab._trial(*pair)

    def test_replacement_is_durable_before_ack(self):
        for mask in range(0, 14, 2):
            with self.subTest(mask=mask), lab._trial(13, mask) as trial:
                path = trial.leg.path
                self.assertEqual(trial.open(lab.events.PATHS[45]), "held")
                before = trial.store.load(travel.SLOT)
                page = trial.open(path)
                saved = trial.store.load(travel.SLOT)
                self.assertNotEqual(saved, before)
                self.assertEqual(trial.index, 1)
                trial.reopen()
                self.assertEqual(trial.respond(path, page, 4), "stale")
                self.assertEqual(trial.open(path), "held")
                self.assertEqual(trial.store.load(travel.SLOT), saved)
                player = trial.snapshot.session.player_state
                expected = lab.events.subset(13, mask).ids + (2431,)
                self.assertEqual(tuple(player.inventory[seq._slot(k)].template_id.value
                                       for k in range(5, 5 + len(expected))), expected)
                self.assertEqual(player.character.fields["gold"], 99)

    def test_decline_and_wrong_tokens_do_not_issue(self):
        for n, key in ((13, "request"), (45, "request"), (13, 14), (13, 15), (45, 31)):
            with self.subTest(n=n, key=key), lab._trial(n, key) as trial:
                leg = trial.leg
                initial = trial.store.load(travel.SLOT)
                page, _ = seq._ready(trial, leg, decline=True)
                self.assertEqual(trial.respond(leg.path, page, 8), "cancelled")
                self.assertEqual(trial.respond(leg.path, page, 4), "stale")
                page = trial.open(leg.path)
                self.assertEqual(trial.respond(leg.path, page, True), "stale")
                page = trial.open(leg.path)
                trial.reopen()
                self.assertEqual(trial.respond(leg.path, page, leg.replies[0]), "stale")
                self.assertEqual(trial.store.load(travel.SLOT), initial)

    def test_retained_subsets_acknowledge_without_saving(self):
        for n, key in ((13, 1), (45, 0), (45, 30)):
            with lab._trial(n, key) as trial:
                path = trial.leg.path
                start = trial.store.load(travel.SLOT)
                page = trial.open(path)
                self.assertEqual(trial.respond(path, page, 4), "invalid_response")
                self.assertEqual(_finish(trial), "kept")
                trial.reopen()
                self.assertEqual(trial.store.load(travel.SLOT), start)

    def test_partial_delivery_is_never_a_restart_image(self):
        for n in (13, 45):
            for key in ("request_factory", "request_insert", "delivery_factory", "delivery_insert"):
                with self.subTest(n=n, key=key), lab._trial(n, key) as trial:
                    start = trial.store.load(travel.SLOT)
                    draft = trial._partial()
                    self.assertFalse(draft.session.player_state.inventory)
                    if key.startswith("delivery"):
                        self.assertTrue(trial.snapshot.session.player_state.inventory)
                        self.assertEqual(draft.session.world_flags == trial.snapshot.session.world_flags, n == 45)
                    self.assertFalse(trial._publish(draft))
                    outcome = "stopped" if n == 45 and key.startswith("delivery") else "missing_reward"
                    self.assertEqual(_finish(trial), outcome)
                    trial.reopen()
                    self.assertEqual(trial.store.load(travel.SLOT), start)
        with lab._trial(45, 31) as trial:
            self.assertIsNone(trial.leg.after)
            self.assertFalse(trial._publish(trial._partial()))
            self.assertEqual(_finish(trial), "stopped")
            trial.reopen()
            self.assertEqual(len(trial.snapshot.session.player_state.inventory), 5)
            self.assertEqual(trial.index, 0)

    def test_atomic_replace_failure_retry_on_every_write(self):
        for name, (status, leg) in lab._cases().items():
            if status not in lab.WRITABLE:
                continue
            with self.subTest(name=name), lab._Trial(name) as trial:
                original = trial.store.load(travel.SLOT)
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    if status == "replacement":
                        result = trial.open(leg.path)
                    else:
                        page, button = seq._ready(trial, leg)
                        result = trial.respond(leg.path, page, button)
                self.assertEqual(result, "rejected")
                self.assertIsNone(trial.pending)
                self.assertEqual(list(trial.store.root.glob("*.tmp")), [])
                trial.reopen()
                self.assertEqual(trial.store.load(travel.SLOT), original)
                self.assertIn(_finish(trial), ("committed", "closed"))
                trial.reopen()
                self.assertEqual(trial.index, 1)
                self.assertEqual(trial.open(leg.path), "held")
                self.assertFalse(trial._publish(trial.snapshot))

    def test_profiles_with_same_reward_are_not_interchangeable(self):
        with lab._trial(13, 14) as a, lab._trial(13, 15) as b:
            self.assertEqual(_finish(a), "committed")
            self.assertEqual(a.leg.after, b.leg.after)
            self.assertFalse(b._publish(a.snapshot))
            page, answer = seq._ready(b, b.leg)
            foreign = a.store.load(travel.SLOT)
            b.store.save(travel.SLOT, foreign)
            self.assertEqual(b.respond(b.leg.path, page, answer), "stale")
            self.assertEqual(b.store.load(travel.SLOT), foreign)
            with self.assertRaises(ValueError):
                b.reopen()


if __name__ == "__main__":
    unittest.main()
