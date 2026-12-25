"""Fault injection at the disposable exchange trial's confirmation and save boundaries."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_lab as lab
from tools.stoneage_local_runtime_save import encode_local_runtime_save
from tools.stoneage_quest_exchange_reconcile import REPLAY, sample_index


class TrialIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        samples = [s for s in sample_index().values() if s.decision == REPLAY]
        cls.double = next(s for s in samples if s.ids == (2469,) * 8)
        cls.left, cls.right = sorted((s for s in samples if s.ids == (2446,) * 11),
                                    key=lambda s: s.site.key)

    def last_step(self, trial):
        key = trial.sample.site.key
        first = trial.open(key)
        self.assertEqual(first.phase, "first")
        last = trial.respond(key, first, 4)
        self.assertEqual(last.phase, "last")
        return last

    def assert_unpublished(self, trial, step):
        self.assertIsNone(trial.pending)
        self.assertEqual(trial.respond(trial.sample.site.key, step, 1), "stale")
        self.assertEqual(encode_local_runtime_save(trial.snapshot), trial.initial)
        self.assertEqual(trial.store.load(lab.SLOT), trial.initial)

    def test_rejects_forged_sample_and_occupied_slot_before_writing(self):
        altered = replace(self.double.outcome, requested=(1, 1))
        with patch.object(lab.LocalFilesystemPersistenceStore, "save") as save:
            with self.assertRaisesRegex(ValueError, "noncanonical sample"):
                lab.Trial(replace(self.double, outcome=altered))
            with patch.object(lab.LocalFilesystemPersistenceStore, "load", return_value="other"):
                with self.assertRaisesRegex(ValueError, "occupied test slot"):
                    lab.Trial(self.double)
            save.assert_not_called()

    def test_same_bag_and_same_site_do_not_share_a_store_or_step(self):
        key = self.double.site.key
        with lab.Trial(self.double) as a, lab.Trial(self.double) as b:
            roots = a.store.root, b.store.root
            self.assertNotEqual(*roots)
            self.assertEqual(a.initial, b.initial)
            left, right = self.last_step(a), self.last_step(b)
            for attr in ("store", "sample", "initial", "pending", "snapshot"):
                with self.subTest(attr=attr), self.assertRaises(AttributeError):
                    setattr(a, attr, getattr(b, attr))
            self.assertEqual(a.respond(key, right, 1), "stale")
            self.assert_unpublished(a, left)
            self.assertIs(b.pending, right)
            self.assertEqual(b.store.load(lab.SLOT), b.initial)
        self.assertFalse(any(root.exists() for root in roots))

    def test_wrong_site_phase_or_response_consumes_only_the_active_prompt(self):
        key = self.left.site.key
        self.assertEqual(key[1], 1)
        self.assertNotEqual(self.left.site.floor, self.right.site.floor)
        with lab.Trial(self.left) as trial:
            for wrong_key in (self.right.site.key, (key[0], True), list(key)):
                step = self.last_step(trial)
                self.assertEqual(trial.respond(wrong_key, step, 1), "stale")
                self.assert_unpublished(trial, step)
            first = trial.open(key)
            self.assertEqual(trial.respond(key, first, 1), "invalid_response")
            self.assertEqual(trial.respond(key, first, 4), "stale")
            for value, reason in ((4, "invalid_response"), (8, "invalid_response"), (True, "stale")):
                step = self.last_step(trial)
                self.assertEqual(trial.respond(key, step, value), reason)
                self.assert_unpublished(trial, step)
            step = self.last_step(trial)
            self.assertEqual(trial.respond(key, lab.Step("last"), 1), "stale")
            self.assert_unpublished(trial, step)

    def test_live_inventory_change_and_failed_reload_invalidate_the_step(self):
        key = self.double.site.key
        with lab.Trial(self.double) as trial:
            step = self.last_step(trial)
            inv = trial.snapshot.session.player_state.inventory
            slot = lab.InventorySlot(0)
            inv[slot] = replace(inv[slot], view={"fixture": lab.CONTRACT, "pile": 2})
            self.assertEqual(trial.respond(key, step, 1), "stale")
            self.assertEqual(trial.store.load(lab.SLOT), trial.initial)
            trial.reload()
            step = self.last_step(trial)
            trial.store.save(lab.SLOT, "{}")
            with self.assertRaises(ValueError):
                trial.reload()
            self.assertIsNone(trial.pending)
            self.assertEqual(trial.respond(key, step, 1), "stale")
            self.assertEqual(trial.store.load(lab.SLOT), "{}")

    def test_intervening_external_save_survives_staging(self):
        key = self.left.site.key
        with lab.Trial(self.left) as trial, lab.Trial(self.right) as other:
            step = self.last_step(trial)
            stage = lab._stage

            def intervene(snapshot, sample):
                candidate = stage(snapshot, sample)
                trial.store.save(lab.SLOT, other.initial)
                return candidate

            with patch.object(lab, "_stage", intervene):
                self.assertEqual(trial.respond(key, step, 1), "stale")
            self.assertEqual(encode_local_runtime_save(trial.snapshot), trial.initial)
            self.assertEqual(trial.store.load(lab.SLOT), other.initial)
            trial.reload()
            self.assertEqual(trial.snapshot, other.snapshot)
            self.assertEqual(trial.open(key), "stale")
            self.assertEqual(trial.open(self.right.site.key), "stale")

    def test_second_output_failure_and_wrong_template_publish_nothing(self):
        key = self.double.site.key
        unit = lab._unit
        calls = []

        def fail_second(slot, item):
            calls.append(slot.value)
            if len(calls) == 2:
                raise ValueError("second output failed")
            return unit(slot, item)

        with lab.Trial(self.double) as trial:
            step = self.last_step(trial)
            with patch.object(lab, "_unit", fail_second), self.assertRaisesRegex(ValueError, "second output"):
                trial.respond(key, step, 1)
            self.assertEqual(calls, [0, 1])
            self.assert_unpublished(trial, step)
            step = self.last_step(trial)
            with patch.object(lab, "_unit", lambda slot, item: unit(slot, item + 1)):
                with self.assertRaisesRegex(ValueError, "unexpected staged output"):
                    trial.respond(key, step, 1)
            self.assert_unpublished(trial, step)

    def test_replace_failure_preserves_original_bytes_and_cleans_temporary_file(self):
        key = self.double.site.key
        with lab.Trial(self.double) as trial:
            step = self.last_step(trial)
            original, = trial.store.root.iterdir()
            before = original.read_bytes()
            with patch("tools.stoneage_local_filesystem_persistence.os.replace",
                       side_effect=OSError("replace refused")) as rename:
                with self.assertRaisesRegex(OSError, "replace refused"):
                    trial.respond(key, step, 1)
            rename.assert_called_once()
            self.assertEqual(list(trial.store.root.iterdir()), [original])
            self.assertEqual(original.read_bytes(), before)
            self.assert_unpublished(trial, step)
            trial.reload()
            self.assertEqual(trial.respond(key, self.last_step(trial), 1), "replayed")
            saved = trial.snapshot
            trial.reload()
            self.assertEqual(trial.snapshot, saved)


if __name__ == "__main__":
    unittest.main()
