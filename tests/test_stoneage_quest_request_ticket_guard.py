from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from tools import stoneage_quest_request_ticket_guard as guard


class DisposableOrders(unittest.TestCase):
    def test_overlap_is_not_double_counted(self):
        result = guard.report()
        self.assertEqual(result["per_counter"], dict(consistent_control=8, reduced=8, slot_mismatch=12,
                         no_debit=8, balance_mismatch=8, declined=33, partial=12))
        self.assertEqual(result["disposable_orders"], {"control_saved": 8, "aborted": 8})
        self.assertEqual((result["second_failure_rollbacks"], result["failed_write_controls"],
                          result["stale_retries"]), (4, 8, 8))
        self.assertFalse(any(result["limits"].values()))

    def test_partial_draft_does_not_modify_initial_image(self):
        row = guard.joint._expected()[3]
        with TemporaryDirectory() as root:
            store = guard.seq.LocalFilesystemPersistenceStore(Path(root))
            payload = guard._image(guard.PREFIX, guard.GOLD)
            store.save(guard.SLOT, payload)
            trial = Mock(wraps=store)
            self.assertEqual(guard._try(trial, row), "aborted")
            trial.save.assert_not_called()
            self.assertEqual(store.load(guard.SLOT), payload)
            first = guard.seq._decode(guard.PROFILE, payload)
            staged = guard._stage(first, row)
            self.assertEqual(len(staged.session.player_state.inventory), 8)
            self.assertEqual(len(first.session.player_state.inventory), 7)

    def test_reject_drift_in_amount_ticket_slot_and_identity(self):
        initial = guard._image(guard.PREFIX, guard.GOLD)
        store = Mock()
        store.load.return_value = initial
        original = guard.joint._expected()[0]
        for key, change in (("gold", 1000000), ("result", True), ("debit", [0]), ("tax_input", 200),
                            ("added", [[12, 9, 2423]]), ("added", [[11, 9, 2422]]), ("case", [1, 0, 1, 24])):
            with self.subTest(key=key):
                self.assertEqual(guard._try(store, dict(original, **{key: change})), "unmeasured")
        store.save.assert_not_called()

    def test_recheck_before_save_after_external_change(self):
        store = Mock()
        store.load.side_effect = [guard._image(guard.PREFIX, guard.GOLD), guard._image(guard.PREFIX, 99)]
        self.assertEqual(guard._try(store, guard.joint._expected()[0]), "stale")
        store.save.assert_not_called()

    def test_correct_result_with_wrong_staged_image_never_commits(self):
        from unittest.mock import patch
        store = Mock()
        store.load.return_value = guard._image(guard.PREFIX, guard.GOLD)
        bad = guard._fixture(guard.PREFIX + (2422,), guard.GOLD)
        with patch.object(guard, "_stage", return_value=bad):
            self.assertEqual(guard._try(store, deepcopy(guard.joint._expected()[0])), "aborted")
        store.save.assert_not_called()
