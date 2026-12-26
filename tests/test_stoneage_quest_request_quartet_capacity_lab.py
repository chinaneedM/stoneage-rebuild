from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_quartet_capacity_lab as lab


Store = lab.disk.LocalFilesystemPersistenceStore


def _bag(profile, raw):
    items = lab.disk.seq._decode(profile, raw).session.player_state.inventory
    return {k.value+5: (v.template_id.value, v.view["origin"]["step"]) for k, v in items.items()}


class QuartetCapacityTests(unittest.TestCase):
    def test_only_original_filler_vacancies_may_create_a_trial(self):
        for used, holes in ((12, ()), (13.0, ()), (15, [5]), (15, (5.0,)), (15, (7, 5)),
                            (14, (5, 5)), (14, (19,)), (13, (5, 6)), (13, (18,)), (13, (19,))):
            with self.subTest(used=used, holes=holes), patch.object(Store, "save") as save:
                with self.assertRaises(ValueError):
                    lab.Trial(used, holes)
                save.assert_not_called()

    def test_source_and_prior_grant_origins_survive_a_sparse_final_retry(self):
        source = lab.handoff._plan("loaded-13")
        raw = source.images[-1]
        prior = _bag(source.profile, raw)
        self.assertEqual((prior[5], prior[18], prior[19]), ((2479, 0), (2421, 6), (1052, 5)))
        with lab.Trial(13, (5,)) as trial:
            root = trial.store.root
            self.assertIsNone(trial.store.load(lab.handoff.SLOT))
            surviving = {p: unit for p, unit in prior.items() if p != 5}
            self.assertEqual(_bag(trial.profile, trial.store.load(lab.SLOT)), surviving)
            self.assertEqual(trial.steps[0].grants, ((5, 1357),))
            self.assertTrue(trial.apply(0, trial.steps[0]))
            fresh = Store(root)
            self.assertEqual(_bag(trial.profile, fresh.load(lab.SLOT)), {**surviving, 5: (1357, 8)})
            self.assertEqual(trial.reload(), (1,))
        self.assertFalse(root.exists())
        self.assertEqual(source.images[-1], raw)
        with self.assertRaises(ValueError):
            trial.reload()

    def test_insufficient_space_never_stages_a_partial_grant_or_writes_a_cursor(self):
        for key in ((13, ()), (14, ()), (15, ()), (15, (7,))):
            with self.subTest(key=key), lab.Trial(*key) as trial:
                blocked, = trial.steps
                before = trial.store.load(lab.SLOT)
                with patch.object(lab.disk, "_stage", side_effect=AssertionError("blocked draft")), \
                        patch.object(Store, "save", side_effect=AssertionError("blocked write")):
                    for _ in range(2):
                        self.assertFalse(trial.apply(0, blocked))
                        self.assertEqual(trial.reload(), (0, 1))
                self.assertEqual(trial.store.load(lab.SLOT), before)

    def test_same_surviving_actor_still_belongs_to_two_different_histories(self):
        with lab.Trial(14, (6, 17)) as left, lab.Trial(15, (6, 17, 19)) as right:
            self.assertEqual(left.steps, right.steps)
            self.assertIsNot(left.steps[0], right.steps[0])
            self.assertNotEqual(left.profile, right.profile)
            before, other = (t.store.load(lab.SLOT) for t in (left, right))
            self.assertEqual(_bag(left.profile, before), _bag(right.profile, other))
            self.assertNotEqual(before, other)
            with patch.object(lab.disk, "_stage", side_effect=AssertionError("foreign draft")), \
                    patch.object(Store, "save", side_effect=AssertionError("foreign write")):
                for index, step in ((0, right.steps[0]), (0, replace(left.steps[0])),
                                    (False, left.steps[0]), (0.0, left.steps[0]), (1, left.steps[1])):
                    with self.assertRaises(ValueError):
                        left.apply(index, step)
            left.store.save(lab.SLOT, other)
            with self.assertRaises(ValueError):
                left.reload()
            with self.assertRaises(ValueError):
                left.apply(0, left.steps[0])
            self.assertEqual(left.store.load(lab.SLOT), other)

    def test_two_vacancies_hold_event_nine_and_three_allow_completion(self):
        for holes, commits in (((5, 17), 3), ((5, 8, 17), 4)):
            with self.subTest(holes=holes), lab.Trial(15, holes) as trial:
                a, b = holes[:2]
                self.assertEqual(trial.steps[0].grants, ((a, 2419), (b, 2420)))
                with patch.object(Store, "save", autospec=True, side_effect=Store.save) as save:
                    for i, step in enumerate(trial.steps):
                        self.assertEqual(trial.apply(i, step), i < commits)
                        if i < commits:
                            with self.assertRaises(ValueError):
                                trial.apply(i, step)
                    self.assertEqual(save.call_count, commits)
                self.assertEqual(trial.reload(), (3, 4) if commits == 3 else (4,))
                bag = _bag(trial.profile, trial.store.load(lab.SLOT))
                self.assertEqual((bag[a], bag[b]), ((2421, 7), (1052, 6)))
                if commits == 4:
                    self.assertEqual(bag[holes[2]], (1357, 8))
                self.assertEqual(trial.steps[-1].after.now, (9,) if commits == 3 else ())

    def test_changed_disk_or_redirected_recipient_wins_over_a_staged_grant(self):
        stage = lab.disk._stage
        for redirect in (False, True):
            with self.subTest(redirect=redirect), lab.Trial(13, (6,)) as trial, lab.Trial(13, (6,)) as peer:
                original = trial.store
                before = original.load(lab.SLOT)
                self.assertEqual(peer.store.load(lab.SLOT), before)

                def intervene(*args):
                    draft = stage(*args)
                    if redirect:
                        trial.store = peer.store
                    else:
                        original.save(lab.SLOT, before + "\n")
                    return draft

                with patch.object(lab.disk, "_stage", intervene), self.assertRaises(ValueError):
                    trial.apply(0, trial.steps[0])
                self.assertEqual(original.load(lab.SLOT), before if redirect else before + "\n")
                self.assertEqual(peer.store.load(lab.SLOT), before)

    def test_lost_second_token_and_failed_replace_leave_the_same_retry_available(self):
        stage = lab.disk._stage

        def lose_second(*args):
            draft = stage(*args)
            del draft.session.player_state.inventory[lab.disk.seq._slot(19)]
            return draft

        with lab.Trial(14, (7,)) as trial:
            before = trial.store.load(lab.SLOT)
            step = trial.steps[0]
            self.assertEqual(step.grants, ((7, 2419), (19, 2420)))
            with patch.object(lab.disk, "_stage", lose_second), \
                    patch.object(Store, "save", side_effect=AssertionError("short grant")):
                with self.assertRaises(ValueError):
                    trial.apply(0, step)
            with patch("os.replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
                trial.apply(0, step)
            self.assertFalse(list(trial.store.root.glob("*.tmp")))
            self.assertEqual(trial.store.load(lab.SLOT), before)
            self.assertEqual(trial.reload(), (0,))
            self.assertTrue(trial.apply(0, step))
            self.assertEqual(trial.reload(), (1,))
