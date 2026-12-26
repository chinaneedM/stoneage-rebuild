"""Kill a disposable service attempt, then retry from disk in a new interpreter."""
from contextlib import ExitStack
from hashlib import sha256
import multiprocessing
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_random_recovery as recovery
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore

INTERRUPTED = 83


def _attempt(root, key, cut=None):
    row = recovery.cases()[key]
    slots = row["before"][0]
    events = []
    for physical in row["cleared"]:
        slots = [pair for pair in slots if pair[0] != physical]
        events.append(("removed", slots))
    events.append(("refused", slots))
    write = Mock(side_effect=AssertionError("unexpected disk write during refusal"))

    def observe(stage, remaining):
        if not events or (stage, remaining) != events.pop(0):
            raise AssertionError("wrong draft slots or callback order")
        if (stage, len(remaining)) == cut:
            write.assert_not_called()
            os._exit(INTERRUPTED)

    with patch.object(LocalFilesystemPersistenceStore, "save", write), \
            patch.object(tempfile, "mkstemp", write), patch.object(os, "replace", write):
        before = recovery.inspect_slot(root, key)
        result = recovery.attempt(root, key, row, observe=observe)
        if cut is not None:
            raise AssertionError("interruption point not reached")
        if events or result != "service_refused" or recovery.inspect_slot(root, key) != before:
            raise AssertionError("cold retry skipped the prefix or changed the saved actor")
        write.assert_not_called()


def _retry(profiles):
    # Only paths and keys cross into this interpreter. No old plan, cursor or actor.
    for root, key in profiles:
        _attempt(root, key)


class RandomServiceCrashTests(unittest.TestCase):
    def _child(self, method, target, args, code):
        process = multiprocessing.get_context(method).Process(target=target, args=args)
        process.start()
        try:
            process.join(timeout=120)
            self.assertFalse(process.is_alive(), "service subprocess timed out")
            self.assertEqual(process.exitcode, code)
        finally:
            if process.is_alive():
                process.kill()
                process.join(timeout=5)
            process.close()

    def _image(self, root, key):
        directory = root / sha256(key.encode()).hexdigest()
        slot = directory / (sha256(recovery.SLOT.encode()).hexdigest() + ".save.json")
        self.assertEqual(set(root.rglob("*")), {directory, slot})
        raw = slot.read_bytes()
        self.assertEqual(raw, recovery.inspect_slot(root, key).encode("utf-8"))
        return raw

    def test_process_exit_during_debit_and_before_refusal(self):
        rows = recovery.cases()
        two = next(k for k, r in rows.items() if r["kind"] == "variant" and r["control"] == "two")
        fork = next(k for k, r in rows.items() if r["kind"] == "fork" and r["before"][2])
        carried, = (k for k, r in rows.items() if r["kind"] == "carried" and r["control"] == "normal")
        first, second = rows[two]["before"][0]
        self.assertEqual((first[0], second[0], first[1]), (5, 6, second[1]))
        self.assertEqual(rows[two]["cleared"], [5, 6])
        self.assertEqual(rows[fork]["cleared"], [5])
        self.assertEqual(rows[carried]["before"], [[[5, 1292]], [71, 72], [4, 69, 70, 122, 123], 1, 20])
        self.assertEqual(rows[carried]["cleared"], [])

        # Only interrupted writers may reuse the expensive public evidence cache.
        writer = "fork" if sys.platform == "linux" and threading.active_count() == 1 else "spawn"
        images = {}
        with ExitStack() as stack:
            for key, cut in ((two, ("removed", 1)), (two, ("removed", 0)),
                             (fork, ("refused", 0)), (carried, ("refused", 1))):
                temp = tempfile.TemporaryDirectory(prefix="quest-random-")
                root = Path(stack.enter_context(temp)).resolve()
                recovery.seed(root, key)
                images[root, key] = self._image(root, key)
                self._child(writer, _attempt, (root, key, cut), INTERRUPTED)
                self.assertEqual(self._image(root, key), images[root, key])

            self._child("spawn", _retry, (tuple(images),), 0)
            for (root, key), original in images.items():
                self.assertEqual(self._image(root, key), original)
        self.assertFalse(any(root.exists() for root, _ in images))
