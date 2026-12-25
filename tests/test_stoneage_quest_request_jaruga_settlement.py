from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_jaruga_settlement as s


@contextmanager
def opened(name):
    with TemporaryDirectory() as root:
        store = s.LocalFilesystemPersistenceStore(Path(root))
        store.save(s.SLOT, s.encode(s._samples()[name].image()))
        yield s._Trial(name, store)


class MaterialSettlement(unittest.TestCase):
    def test_all_profiles(self):
        report = s.lab_report()
        self.assertFalse(any(report["limits"].values()))
        self.assertEqual(report["profiles"], 24)
        self.assertEqual(report["outcomes"], dict(held=2, paid=20, token_only=2))
        self.assertEqual(report["aborted"], 44)

    def test_each_replace_failure_is_retriable_once(self):
        writes = 0
        for key, case in s._samples().items():
            if not case.responses:
                continue
            with opened(key) as trial:
                before = trial.store.load(s.SLOT)
                token = trial.answer(trial.open(), 4)
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    self.assertEqual(trial.answer(token, 1), "rejected")
                self.assertEqual(before, trial.store.load(s.SLOT))
                trial.reload()
                self.assertEqual(trial.answer(token, 1), "stale")
                self.assertEqual(trial.answer(trial.answer(trial.open(), 4), 1), "committed")
                trial.reload()
                self.assertEqual(trial.open(), "held")
                self.assertEqual(trial.snapshot.session.player_state.character.fields["gold"], case.gold)
                writes += 1
        self.assertEqual(writes, 22)

    def test_lost_reward_after_debit_and_credit_does_not_commit(self):
        with opened("count_14") as trial:
            before = trial.store.load(s.SLOT)
            for fault in ("factory","insert"):
                draft = trial._stage(fault).session.player_state
                self.assertEqual(draft.character.fields["gold"], 20099)
                self.assertFalse(draft.inventory)
                token = trial.answer(trial.open(), 4)
                self.assertEqual(trial.answer(token, 1, fault=fault), "aborted")
                self.assertEqual(before, trial.store.load(s.SLOT))
            self.assertEqual(trial.answer(trial.answer(trial.open(), 4), 1), "committed")
            trial.reload()
            player = trial.snapshot.session.player_state
            self.assertEqual(player.inventory[s.seq._slot(5)].template_id.value, 2481)
            self.assertEqual(player.character.fields["gold"], 20099)

    def test_preserve_holes_and_nonuniform_tool_debit(self):
        for key, expected in (("tool_11", []), ("tool_12", [(5,2467)]), ("tool_13", []),
                              ("carried_11", [(5,2465),(7,2484)])):
            with opened(key) as trial:
                self.assertEqual(trial.answer(trial.answer(trial.open(), 4), 1), "committed")
                trial.reload()
                bag = trial.snapshot.session.player_state.inventory
                self.assertEqual(bag.keys(), {s.seq._slot(k) for k, _ in expected})
                for k, n in expected:
                    self.assertEqual(bag[s.seq._slot(k)].template_id.value, n)

    def test_confirmation_expires_on_reload_or_altered_balance(self):
        with opened("count_1") as trial:
            token = trial.answer(trial.open(), 4)
            self.assertEqual(trial.answer(token, True), "stale")
            token = trial.answer(trial.open(), 4)
            trial.reload()
            self.assertEqual(trial.answer(token, 1), "stale")
            token = trial.answer(trial.open(), 4)
            player = trial.snapshot.session.player_state
            player.character = s.PlayerState({**player.character.fields, "gold": 100})
            self.assertEqual(trial.answer(token, 1), "stale")
            trial.reload()
            self.assertEqual(trial.snapshot.session.player_state.character.fields["gold"], 99)

    def test_no_other_profile_and_no_unmeasured_balance(self):
        with opened("count_2") as trial, opened("count_3") as other:
            token = trial.answer(trial.open(), 4)
            trial.store.save(s.SLOT, other.store.load(s.SLOT))
            self.assertEqual(trial.answer(token, 1), "stale")
            with self.assertRaises(ValueError):
                trial.reload()
            with self.assertRaises(ValueError):
                s._Trial("count_15", trial.store)
