"""Interrupt only a spawned writer using the parent's disposable save root."""
import multiprocessing
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_delivery_restart as delivery


BEFORE, AFTER = 71, 72


def _interrupt(site, root, step, phase):
    trial = delivery._Trial._resume(site, root)
    if trial.store.root != root or trial.index != step:
        raise AssertionError("child did not resume the expected delivery")
    destination = trial.store._slot_path(delivery.SLOT)
    replace = os.replace

    def cut(source, target):
        path = Path(source)
        if path.parent != root or path.suffix != ".tmp" or Path(target) != destination:
            raise AssertionError("unexpected replacement outside the delivery slot")
        if phase == BEFORE:
            os._exit(BEFORE)
        replace(source, target)
        os._exit(AFTER)

    with patch.object(os, "replace", cut):
        trial.commit(step)
    raise AssertionError("commit did not replace the save")


def _clean_images(site):
    with delivery._Trial(site) as trial:
        images = [trial.store.load(delivery.SLOT)]
        for step in (0, 1):
            trial.commit(step)
            trial.reload()
            images.append(trial.store.load(delivery.SLOT))
        return images


class DeliveryRestartTests(unittest.TestCase):
    def _crash(self, site, root, step, phase):
        child = multiprocessing.get_context("spawn").Process(
            target=_interrupt, args=(site, root, step, phase))
        child.start()
        try:
            child.join(timeout=30)
            if child.is_alive():
                self.fail("delivery writer timed out")
            self.assertEqual(child.exitcode, phase)
        finally:
            if child.is_alive():
                child.kill()
                child.join(timeout=5)
            child.close()

    def _check(self, site, step, phase, images):
        with delivery._Trial(site) as trial:
            root = trial.store.root
            if step:
                trial.commit(0)
            self.assertEqual(trial.store.load(delivery.SLOT), images[step])
            self._crash(site, root, step, phase)

            # A flushed draft is byte-for-byte valid before the rename.
            # Its existence must never advance the committed step.
            drafts = list(root.glob("*.tmp"))
            self.assertEqual(len(drafts), int(phase == BEFORE))
            if drafts:
                self.assertEqual(drafts[0].read_bytes(), images[step + 1].encode("utf-8"))
            expected = step + int(phase == AFTER)
            self.assertEqual(trial.store.load(delivery.SLOT), images[expected])
            trial.reload()
            self.assertEqual(trial.index, expected)
            fresh = delivery._Trial._resume(site, root)
            self.assertEqual(fresh.index, expected)
            self.assertEqual(fresh.store.load(delivery.SLOT), images[expected])
            if phase == BEFORE:
                fresh.commit(step)
            fresh.reload()
            self.assertEqual(fresh.index, step + 1)
            self.assertEqual(fresh.store.load(delivery.SLOT), images[step + 1])
            with patch.object(type(fresh.store), "save", side_effect=AssertionError("duplicate write")):
                with self.assertRaises(ValueError):
                    fresh.commit(step)
            self.assertEqual(fresh.store.load(delivery.SLOT), images[step + 1])
        self.assertFalse(root.exists())

    def test_cold_restart_on_both_sides_of_each_replace(self):
        for site in (171, 172, 173):
            images = _clean_images(site)
            self.assertEqual(len(set(images)), 3)
            for step in (0, 1):
                for phase in (BEFORE, AFTER):
                    with self.subTest(site=site, step=step, phase=phase):
                        self._check(site, step, phase, images)


if __name__ == "__main__":
    unittest.main()
