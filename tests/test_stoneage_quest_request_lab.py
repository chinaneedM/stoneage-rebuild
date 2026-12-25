"""Exercise both commit points and the intervening saves in the 3/5 fixture."""
from collections import Counter
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_lab as lab


class RequestChainLab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.steps = lab._chain()

    def commit(self, trial, step):
        key = step.site.key
        self.assertEqual(trial.approach(key), "adjacent")
        token, button = lab._pending(trial, step)
        result = trial.respond(key, token, button)
        if step.header == lab.REQUEST:
            self.assertEqual(result.header, (0, 1, 231))
            self.assertEqual(trial.respond(key, result, 1), "closed")
        else:
            self.assertEqual(result, "committed")
        self.assertEqual(trial.snapshot, lab._fixture(step.after, step.site))
        self.assertTrue(trial.unchanged())

    def test_all_trials_end_once_and_leave_no_save(self):
        writes = Counter()
        save = lab.LocalFilesystemPersistenceStore.save

        def count(store, slot, payload):
            save(store, slot, payload)
            writes[store.root] += 1

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count):
            result = lab.lab_report()
        self.assertEqual(result, json.loads(json.dumps(result)))
        self.assertEqual(result["rollback_retried"], {"factory": 3, "insert": 3})
        self.assertEqual(result["changed_bag"], 10)
        self.assertEqual(result["terminal"], dict(now=[], end=[3, 5], items=[2448]))
        self.assertEqual((result["committed_and_reopened"], result["receipt_only"]), (12, 6))
        self.assertFalse(any(result["limits"].values()))
        # Initial write, four effects and three explicit fixture site changes.
        self.assertEqual(list(writes.values()), [8, 8, 8])
        self.assertTrue(all(not path.exists() for path in writes))

    def test_only_exact_measured_rows_and_site_pairs_are_allowed(self):
        from tools.stoneage_quest_request_chain import replay_steps
        from tools.stoneage_quest_request_sites import paired_sites

        rows = replay_steps()
        refs = (*paired_sites(3), *paired_sites(5))
        for bad in ({"ordinal": True}, {"ordinal": 0}, {"event": 5}, {"path": rows[1]["path"]},
                    {"after": (2416, 2416)}, {"post_now": ()}, {"post_now": (3.0,)}, {"post_end": (3,)}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lab._bind(({**rows[0], **bad}, *rows[1:]), refs)
        for bad in ({"qualification": "held"}, {"x": refs[0]["x"] + 1}, {"key": refs[1]["key"]},
                    {"script_sha256": refs[1]["script_sha256"]}, {"key": [refs[0]["key"][0], False]},
                    {"block_sha256": refs[1]["block_sha256"]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lab._bind(rows, ({**refs[0], **bad}, *refs[1:]))
        with self.assertRaises(ValueError):
            lab._bind(rows[:-1], refs)
        with patch.object(lab.LocalFilesystemPersistenceStore, "load", return_value="occupied"), \
                patch.object(lab.LocalFilesystemPersistenceStore, "save") as save:
            with self.assertRaisesRegex(ValueError, "occupied"):
                lab._Trial()
            save.assert_not_called()

    def test_actual_buttons_flag_sets_same_actor_priority_and_unacknowledged_receipt(self):
        left, right = self.steps[0].site.key, self.steps[1].site.key
        self.assertEqual([s.site.key for s in self.steps], [left, right, right, left])
        self.assertEqual([(s.ordinal, s.event) for s in self.steps], [(1, 3), (0, 3), (1, 5), (0, 5)])
        with lab._Trial() as trial:
            for i, step in enumerate(self.steps):
                key = step.site.key
                self.assertEqual(trial.approach(key), "adjacent")
                initial = trial.store.load(lab.SLOT)
                first = trial.open(key)
                self.assertIs(first.step, step)
                self.assertEqual(first.header, (0, 12, 234 if i % 2 == 0 else 235))
                last = trial.respond(key, first, 4)
                if i % 2:
                    self.assertEqual(last.header, (0, 1, 430))
                    self.assertEqual(trial.store.load(lab.SLOT), initial)
                    self.assertEqual(trial.respond(key, last, 1), "committed")
                else:
                    self.assertEqual(last.header, (0, 1, 231))
                saved = trial.store.load(lab.SLOT)
                self.assertNotEqual(initial, saved)
                # Reload immediately after the mutating click, even before 231 is closed.
                trial.reload()
                session = trial.snapshot.session
                expected = {0: {"NOWEV:3"}, 1: {"ENDEV:3"}, 2: {"ENDEV:3", "NOWEV:5"},
                            3: {"ENDEV:3", "ENDEV:5"}}[i]
                self.assertEqual(session.world_flags, {"fixture:keep"} | {f"{lab.CONTRACT}:{k}" for k in expected})
                self.assertEqual(session.player_state.character.fields, {"level": 1, "gold": 99})
                self.assertEqual([v.template_id.value for v in session.player_state.inventory.values()],
                                 [[2416], [], [2423], [2448]][i])
                self.assertEqual(trial.respond(key, last, 1), "stale")
                self.assertEqual(trial.respond(key, first, 4), "stale")
                if i % 2 == 0:
                    self.assertEqual(trial.open(key), "held")
                self.assertEqual(trial.store.load(lab.SLOT), saved)
            self.assertEqual(trial.open(left), "complete")

    def test_wrong_actor_button_foreign_and_superseded_prompts(self):
        key, other = self.steps[0].site.key, self.steps[1].site.key
        with lab._Trial() as trial, lab._Trial() as peer:
            foreign = peer.open(key)
            self.assertNotEqual(trial.store.root, peer.store.root)
            self.assertEqual(trial.open(other), "stale")
            for wrong in (list(key), (key[0], False), (key[0], 0.0), other):
                token = trial.open(key)
                self.assertEqual(trial.respond(wrong, token, 4), "stale")
                self.assertEqual(trial.respond(key, token, 4), "stale")
            for wrong in (foreign, replace(foreign), None, trial.open(key)):
                active = trial.open(key)
                self.assertEqual(trial.respond(key, wrong, 4), "stale")
                self.assertEqual(trial.respond(key, active, 4), "stale")
            for button in (True, 4.0, 1, 2):
                result = trial.respond(key, trial.open(key), button)
                self.assertIn(result, ("invalid_response", "stale"))
            self.assertTrue(trial.unchanged() and peer.unchanged())
            self.commit(trial, self.steps[0])
            self.assertEqual(trial.approach(other), "adjacent")
            token, _ = lab._pending(trial, self.steps[1])
            self.assertEqual(trial.respond(other, token, 4), "invalid_response")
            self.assertEqual(trial.respond(other, token, 1), "stale")

    def test_final_factory_or_insert_failure_reverts_both_flags_and_debit(self):
        with lab._Trial() as trial:
            for step in self.steps[:-1]:
                self.commit(trial, step)
            step = self.steps[-1]
            key = step.site.key
            trial.approach(key)
            before = trial.store.load(lab.SLOT)
            for fault in ("factory", "insert"):
                with patch.object(lab, "_reward", wraps=lab._reward) as factory:
                    draft = lab._stage(trial.snapshot, step, fault)
                    self.assertEqual(factory.call_count, int(fault == "insert"))
                self.assertFalse(draft.session.player_state.inventory)
                self.assertEqual(draft.session.world_flags, lab._flags(lab.STATES[-1]))
                token, button = lab._pending(trial, step)
                self.assertEqual(trial.respond(key, token, button, fault=fault), "aborted")
                self.assertEqual(trial.respond(key, token, button), "stale")
                self.assertEqual(trial.store.load(lab.SLOT), before)
                trial.reload()
                self.assertEqual(trial.snapshot, lab._fixture(step.before, step.site))
            self.commit(trial, step)

    def test_external_state_change_and_disappearance_survive_confirmation(self):
        step = self.steps[0]
        key = step.site.key
        with lab._Trial() as trial:
            original = trial.snapshot
            initial = trial.store.load(lab.SLOT)
            session = original.session
            for changed in (replace(original, session=replace(session, world_flags=lab._flags(lab.STATES[1]))),
                            replace(original, occupancy=replace(original.occupancy, upserts=())),
                            replace(original, session=replace(session, player_position=lab.MapPosition(1, 1, 1)))):
                token = trial.open(key)
                payload = lab.encode_local_runtime_save(changed)
                trial.store.save(lab.SLOT, payload)
                self.assertEqual(trial.respond(key, token, 4), "stale")
                trial.reload()
                self.assertEqual(trial.open(key), "stale")
                self.assertEqual(trial.store.load(lab.SLOT), payload)
                trial.store.save(lab.SLOT, initial)
                trial.reload()
            token = trial.open(key)
            trial.store.save(lab.SLOT, "{}")
            with self.assertRaises(ValueError):
                trial.reload()
            trial.store.save(lab.SLOT, initial)
            self.assertEqual(trial.respond(key, token, 4), "stale")

    def test_wrong_award_exception_and_intervening_write_never_publish(self):
        key = self.steps[0].site.key
        with lab._Trial() as trial:
            reward = lab._reward
            with patch.object(lab, "_reward", return_value=reward(2448)):
                self.assertEqual(trial.respond(key, trial.open(key), 4), "rejected")
            with patch.object(lab, "_reward", side_effect=RuntimeError):
                first = trial.open(key)
                with self.assertRaises(RuntimeError):
                    trial.respond(key, first, 4)
                self.assertEqual(trial.respond(key, first, 4), "stale")
            self.assertTrue(trial.unchanged())
            stage = lab._stage

            def intervene(*args):
                draft = stage(*args)
                trial.store.save(lab.SLOT, "other")
                return draft

            with patch.object(lab, "_stage", intervene):
                self.assertEqual(trial.respond(key, trial.open(key), 4), "stale")
            self.assertEqual(trial.store.load(lab.SLOT), "other")

    def test_failed_atomic_replace_is_retryable_on_each_commit(self):
        with lab._Trial() as trial:
            for step in self.steps:
                key = step.site.key
                trial.approach(key)
                path, = trial.store.root.iterdir()
                initial = path.read_bytes()
                token, button = lab._pending(trial, step)
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    with self.assertRaises(OSError):
                        trial.respond(key, token, button)
                self.assertEqual(list(trial.store.root.iterdir()), [path])
                self.assertEqual(path.read_bytes(), initial)
                self.assertTrue(trial.unchanged())
                self.assertEqual(trial.respond(key, token, button), "stale")
                trial.reload()
                self.commit(trial, step)
