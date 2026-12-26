from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_gate_transit_guard as guard


class TransitGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.transit = guard.transit.report()
        cls.handler = guard.transit.handler.report()
        cls.controls = guard._bind(cls.transit, cls.handler)

    def test_scope_and_disposable_fault_controls(self):
        result = guard.report()
        self.assertEqual(result["controls"], 18)
        self.assertEqual(result["saved_forward"], [1086, 4256, 4302, 4304])
        self.assertEqual(result["saved_reverse"], [4257, 4303, 4305])
        self.assertEqual(result["decisions"], dict(forward_saved=4, reverse_saved=3, timed=2,
                                                  no_actor=6, no_map=6, reopened=21))
        self.assertEqual(result["rejected_controls"], dict(changed_before_save=7, changed_result=49,
                         first_read=7, second_read=7, missing=7, missing_marker=20, write_failed=7,
                         no_event=7, repeat=7, repeat_after_return=3))
        self.assertFalse(any(result["limits"].values()))

    def test_reopen_preserves_both_cells_without_an_event(self):
        for ref in guard.ORDINARY:
            c, row = self.controls[ref, "normal"]
            with self.subTest(ref=ref), TemporaryDirectory() as directory:
                store = guard.seq.LocalFilesystemPersistenceStore(Path(directory))
                original = guard._fixture(c, 0)
                store.save(guard.SLOT, guard._pack(original, 0))
                self.assertEqual(guard._try(store, c, row, ref), "forward_saved")
                store = guard.seq.LocalFilesystemPersistenceStore(Path(directory))
                raw = store.load(guard.SLOT)
                landed = guard._open(c, 1, raw)
                self.assertEqual(landed.session.player_position, guard.seq.MapPosition(*c.target))
                self.assertEqual(landed.session.player_state, guard.seq.PersistentPlayerState())
                self.assertFalse(landed.session.world_flags)
                registry = guard.guard._registry(landed)
                self.assertEqual(registry.query(original.session.player_position).object_ids, ("marker-0",))
                self.assertEqual(registry.query(landed.session.player_position).object_ids,
                                 ("marker-1", "marker-2") if c.opposite else ("marker-2",))
                for event in (None, True, 0, 1, 1087, "reverse"):
                    self.assertEqual(guard._try(store, c, row, event), "no_event")
                self.assertEqual(store.load(guard.SLOT), raw)

    def test_explicit_return_does_not_reset_replay_protection(self):
        c, row = self.controls[4302, "normal"]
        with TemporaryDirectory() as directory:
            store = guard.seq.LocalFilesystemPersistenceStore(Path(directory))
            original = guard._fixture(c, 0)
            store.save(guard.SLOT, guard._pack(original, 0))
            self.assertEqual(guard._try(store, c, row, 4303), "stale")
            self.assertEqual(guard._try(store, c, row, 4302), "forward_saved")
            self.assertEqual(guard._try(store, c, row, 4305), "no_event")
            self.assertEqual(guard._try(store, c, row, 4303), "reverse_saved")
            fresh = guard.seq.LocalFilesystemPersistenceStore(Path(directory))
            raw = fresh.load(guard.SLOT)
            self.assertEqual(guard._open(c, 2, raw), original)
            self.assertNotEqual(raw, guard._pack(original, 0))
            for event in (4302, 4303):
                self.assertEqual(guard._try(fresh, c, row, event), "stale")
            self.assertEqual(fresh.load(guard.SLOT), raw)

    def test_no_map_no_actor_and_timed_rows_do_not_commit(self):
        store = Mock()
        for (ref, mode), (c, row) in self.controls.items():
            if mode == "normal" and ref not in (4270, 4309):
                continue
            self.assertEqual(guard._try(store, c, row, ref), "timed" if mode == "normal" else mode)
            if mode == "no_actor":
                self.assertEqual(row["forward"][1:4], [1, 0, row["target"]])
            if mode == "no_map":
                self.assertEqual(row["forward"][0:4], [1, None, None, row["start"]])
        store.save.assert_not_called()

    def test_malformed_receipts_and_wrong_opposite_are_rejected(self):
        c, row = self.controls[4256, "normal"]
        store = Mock()
        for key, value in (("reverse", None), ("birth", 4), ("target", row["start"]), ("unknown", 1)):
            self.assertEqual(guard._try(store, c, dict(row, **{key: value}), c.ref), "unverified")
        for field, value in ((0, True), (4, [False]), (5, [2, 1]), (5, (1, 2)), (6, 2)):
            changed = deepcopy(row)
            changed["forward"][field] = value
            self.assertEqual(guard._try(store, c, changed, c.ref), "unverified")
        store.save.assert_not_called()
        handler = deepcopy(self.handler)
        next(site for site in handler["rows"] if site["ref"] == 4270)["category"] = 3
        with self.assertRaises(ValueError):
            guard._bind(self.transit, handler)
        with self.assertRaises(ValueError):
            guard._bind(dict(self.transit, rows=self.transit["rows"][:-1]), self.handler)

    def test_position_only_or_occupancy_only_draft_cannot_be_saved(self):
        c, row = self.controls[1086, "normal"]
        original, landed = guard._fixture(c, 0), guard._fixture(c, 1)
        store = Mock()
        store.load.return_value = guard._pack(original, 0)
        for broken in (replace(original, session=landed.session), replace(original, occupancy=landed.occupancy)):
            with patch.object(guard, "_stage", return_value=broken):
                self.assertEqual(guard._try(store, c, row, c.ref), "draft_mismatch")
        store.save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
