"""Abruptly exit a disposable worker with a pending prompt, then inspect from scratch."""
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
import multiprocessing
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_pet_recovery as check
from tools.stoneage_quest_exchange_audit import require

INTERRUPTED = 83


def _interrupted(root, names, trip):
    # The parent owns the temporary tree. Exit without closing the live
    # fixtures or saving the open confirmation. No file is copied into place.
    with ExitStack() as stack:
        for name in names:
            tempfile.tempdir = str(root / name)
            fixture = stack.enter_context(check.lab._Trial(name))
            _, text, expected = check._branches()[name]
            require(fixture.apply(json.loads(text)) == expected, "different service outcome")
        tempfile.tempdir = str(root / trip)

        def interrupt(trial):
            final = trial.decide(trial.offer(), 4)
            require(final is trial.pending and final.header == tuple(check.lab.audit.FINAL),
                    "missing live confirmation")
            os._exit(INTERRUPTED)

        check.trips._exercise(trip, inspect_saved=interrupt)
    raise AssertionError("pending page not reached")


def _read(root, name):
    directory, = (root / name).iterdir()
    require(directory.is_dir() and not directory.is_symlink(), "wrong temporary root")
    slot, _, _ = check._images()[name]
    store = check.travel.LocalFilesystemPersistenceStore(directory)
    raw = store.load(slot)
    require(list(directory.iterdir()) == [store._slot_path(slot)], "unexpected sidecar or draft")
    return check.inspect_image(name, raw)


def _cold(root, names):
    # Only directory names cross to this fresh interpreter, never the
    # previous process's actors, cursor, pending page, cache or expected bytes.
    store = check.travel.LocalFilesystemPersistenceStore
    save = store.save

    def outside_recovery_tree(instance, key, raw):
        # Rebuilding the pinned trip plan also exercises the *earlier* event
        # 1 fixtures in separate directories. No target slot may be rewritten.
        require(not instance.root.is_relative_to(root), "recovery attempted to save a target slot")
        return save(instance, key, raw)

    with patch.object(store, "save", outside_recovery_tree):
        check._images()
    with patch.object(store, "save", side_effect=AssertionError("write while reading a checkpoint")):
        observations = [_read(root, name) for name in names]
        require(len({r["image_sha256"] for r in observations}) == len(names), "merged profiles")


def _manifest(root):
    return {p.relative_to(root): (p.stat().st_mtime_ns, sha256(p.read_bytes()).hexdigest())
            if p.is_file() else None for p in root.rglob("*")}


class PetRecoveryTests(unittest.TestCase):
    @staticmethod
    def _child(context, target, args, expected):
        process = multiprocessing.get_context(context).Process(target=target, args=args)
        process.start()
        try:
            process.join(timeout=120)
            if process.is_alive() or process.exitcode != expected:
                raise AssertionError(f"unexpected child status {process.exitcode}, expected {expected}")
        finally:
            if process.is_alive():
                process.kill()
                process.join(timeout=5)
            process.close()

    def test_loaded_decisions_and_returns_remain_distinct(self):
        report = check.report()
        self.assertEqual(report["summary"], dict(cancelled=17, service_refused=17, trips=16,
                                                distinct_saves=50, rejected=1122))
        self.assertFalse(any(report["limits"].values()))
        self.assertEqual(set(Counter(r["trial"] for r in report["decisions"]).values()), {2})
        self.assertEqual(len({r["name"] for r in report["routes"]}), 16)
        self.assertTrue(all(r["actor"] == check.trips.evidence.FULL for r in report["routes"]))
        self.assertTrue(all(r["actor"] != check.trips.evidence.FULL for r in report["decisions"]))

    def test_no_other_slot_can_replace_its_owner(self):
        images = check._images()
        rejected = 0
        for name, (_, _, raw) in images.items():
            check.inspect_image(name, raw)
            for other in images:
                if other != name:
                    with self.assertRaises(ValueError):
                        check.inspect_image(other, raw)
                    rejected += 1
        self.assertEqual(rejected, 2450)

    def test_earlier_images_or_extra_bytes_are_not_final(self):
        for name, plan in check.trips._plans().items():
            _, profile, raw = check._images()[name]
            images = check.travel._images(profile, plan, check.trips._Trial.paths, check.trips._Trial.hometowns[name])
            self.assertEqual(images[-1], raw)
            for changed in (*images[:-1], raw + " ", None):
                with self.assertRaises(ValueError):
                    check.inspect_image(name, changed)

    def test_abrupt_exit_then_fresh_process(self):
        decisions = list(check._branches())
        trip = next(iter(check.trips.NAMES))
        names = (*decisions, trip)
        method = "fork" if sys.platform == "linux" and threading.active_count() == 1 else "spawn"
        with tempfile.TemporaryDirectory(prefix="pet-boundary-check-") as path:
            root = Path(path).resolve()
            for name in names:
                (root / name).mkdir()
            self._child(method, _interrupted, (root, decisions, trip), INTERRUPTED)
            original = _manifest(root)
            self.assertEqual(len(original), 3 * len(names))
            before = [_read(root, name) for name in names]
            self.assertEqual(before[-1]["actor"], check.trips.evidence.FULL)
            self.assertEqual(len({r["trial"] for r in before[:-1]}), 17)
            self._child("spawn", _cold, (root, names), 0)
            self.assertEqual([_read(root, name) for name in names], before)
            self.assertEqual(_manifest(root), original)
        self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()
