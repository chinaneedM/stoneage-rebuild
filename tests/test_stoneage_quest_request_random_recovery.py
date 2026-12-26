"""Isolation and provenance checks for the random service refusal lab."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_random_recovery as lab


class RandomRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="quest-random-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.rows = lab.cases()

    def slot(self, key):
        directory = self.root / sha256(key.encode()).hexdigest()
        return directory / (sha256(lab.SLOT.encode()).hexdigest() + ".save.json")

    def test_all_observations_replay_twice_without_writes(self):
        self.assertEqual(lab.inputs.summary(), dict(
            sources=dict(baseline=34, variant=111, fork=84, carried=3),
            sections=39, groups=76, inputs=226, cleared_inputs=188, slots=214,
            returned_without_clear=32, no_debit=6))
        counts = Counter()
        for k, row in self.rows.items():
            lab.seed(self.root, k)
            raw = self.slot(k).read_bytes()
            refused = row["kind"] != "carried" or row["control"] == "normal"
            expected = []
            slots = row["before"][0]
            for physical in row["cleared"]:
                slots = [pair for pair in slots if pair[0] != physical]
                expected.append(("removed", slots))
            if refused:
                expected.append(("refused", slots))
            with patch.object(lab.disk.LocalFilesystemPersistenceStore, "save",
                              side_effect=AssertionError("save during interrupted service")):
                for _ in range(2):
                    log = []
                    status = lab.attempt(self.root, k, row, observe=lambda *args: log.append(args))
                    self.assertEqual(status, "service_refused" if refused else "uncommitted_prefix")
                    self.assertEqual(log, expected)
                    self.assertEqual(self.slot(k).read_bytes(), raw)
            counts[status] += 1
        self.assertEqual(counts, {"service_refused": 230, "uncommitted_prefix": 2})

    def test_same_digest_and_bag_are_not_actor_identity(self):
        groups = defaultdict(list)
        for k, row in self.rows.items():
            if row["kind"] == "fork":
                groups[row["observation_sha256"]].append(k)
        a, b = next((a, b) for pool in groups.values() for a in pool for b in pool
                    if self.rows[a]["script"] != self.rows[b]["script"]
                    and self.rows[a]["before"] == self.rows[b]["before"])
        for k in (a, b):
            lab.seed(self.root, k)
        with self.assertRaises(ValueError):
            lab.attempt(self.root, a, self.rows[b])
        self.slot(a).write_bytes(self.slot(b).read_bytes())
        with self.assertRaises(ValueError):
            lab.attempt(self.root, a, self.rows[a])

    def test_reject_cooked_result_reordered_slots_and_type_aliases(self):
        key = next(k for k, r in self.rows.items() if r["control"] == "two")
        lab.seed(self.root, key)
        row = self.rows[key]
        spy = Mock()
        for changes in (dict(cleared=[6, 5]), dict(cleared=[5, 5]), dict(group=True),
                        dict(post=row["before"]), dict(debit_called=1), dict(remaining=[[6, 9]]),
                        dict(stop="return"), dict(observation_sha256="0"*64)):
            with self.assertRaises(ValueError):
                lab.attempt(self.root, key, dict(row, **changes), observe=spy)
        row["before"][0].clear()
        with self.assertRaises(ValueError):
            lab.attempt(self.root, key, row, observe=spy)
        spy.assert_not_called()
        self.assertEqual(lab.attempt(self.root, key, lab.cases()[key]), "service_refused")

    def test_stale_partial_file_cannot_repair_or_replace_slot(self):
        key = next(iter(self.rows))
        lab.seed(self.root, key)
        path = self.slot(key)
        partial = path.with_suffix(".tmp")
        partial.write_bytes(path.read_bytes())
        for payload in (b"", b"{}", b"\xff", partial.read_bytes() + b" ", None):
            if payload is None:
                path.unlink()
            else:
                path.write_bytes(payload)
            with self.assertRaises(ValueError):
                lab.attempt(self.root, key, self.rows[key])
            self.assertEqual(path.read_bytes() if path.exists() else None, payload)
            with self.assertRaises(ValueError):
                lab.seed(self.root, key)

    def test_only_disposable_directories(self):
        key = next(iter(self.rows))
        bad = self.root / "quest-random-nested"
        bad.mkdir()
        with self.assertRaises(ValueError):
            lab.seed(bad, key)
        with self.assertRaises(ValueError):
            lab.seed(self.root, "../profile")
        self.assertFalse(list(bad.iterdir()))
        self.assertEqual(list(self.root.iterdir()), [bad])

    def test_failed_routes_never_start_from_measured_final_actor(self):
        plan = lab.handoff._plan("preloaded-71")
        seen = set()
        for key, row in self.rows.items():
            if row["kind"] == "carried":
                lab.seed(self.root, key)
                seen.add(row["history_sha256"])
                target = 6 if row["control"] == "normal" else 2
                self.assertEqual(lab.inspect_slot(self.root, key), plan.images[target])
        self.assertEqual(len(seen), 3)

    def test_observer_cannot_change_source_or_adopt_draft(self):
        key = next(k for k, r in self.rows.items() if r["control"] == "two")
        lab.seed(self.root, key)
        old = lab.inspect_slot(self.root, key)
        def stop(stage, slots):
            slots.clear()
            raise InterruptedError
        with self.assertRaises(InterruptedError):
            lab.attempt(self.root, key, self.rows[key], observe=stop)
        self.assertEqual(lab.inspect_slot(self.root, key), old)
        self.assertEqual(lab.attempt(self.root, key, self.rows[key],
                                     observe=lambda stage, slots: slots.clear()), "service_refused")
        self.assertEqual(lab.inspect_slot(self.root, key), old)
