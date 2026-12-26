from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_request_gate_guard as guard


class LandingGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dialogue = guard.check.report()
        cls.rows = guard.landing._expected()["rows"]
        cls.controls = guard._bind(cls.dialogue, cls.rows)

    def test_single_actor_is_the_only_published_control(self):
        result = guard.report()
        self.assertEqual(result["reopened"], 28)
        self.assertEqual(result["disposable_controls"], dict(control_saved=4, occupied=4,
                                                            source_missing=8, other_layout=12))
        self.assertEqual(result["rejected_controls"], dict(first_read=4, second_read=4, missing=4,
                         changed_before_save=4, changed_snapshot=28, write_failed=4, changed_result=28, repeat=4))
        self.assertFalse(any(result["limits"].values()))

    def test_commit_moves_marker_and_draft_together_without_replacing_items(self):
        for row in self.rows:
            if row["mode"] != "single":
                continue
            control = self.controls[row["birth"], row["gate"], "single"]
            with TemporaryDirectory() as root:
                store = guard.seq.LocalFilesystemPersistenceStore(Path(root))
                before = guard._fixture(control)
                store.save(guard.SLOT, guard.seq.encode_local_runtime_save(before))
                self.assertEqual(guard._try(store, control, row), "control_saved")
                data = guard.seq.LocalFilesystemPersistenceStore(Path(root)).load(guard.SLOT)
                after = guard.seq._decode(control.profile, data)
                self.assertEqual(after.session.player_state, before.session.player_state)
                self.assertEqual(after.session.hometown_ordinal, row["birth"])
                self.assertEqual(after.session.player_position, guard.seq.MapPosition(*row["target"]))
                occupancy = guard._registry(after)
                self.assertEqual(occupancy.query(before.session.player_position).object_ids, ())
                self.assertEqual(occupancy.query(after.session.player_position).object_ids, (guard.ACTOR,))
                self.assertEqual(guard._try(store, control, row), "stale")
                self.assertEqual(store.load(guard.SLOT), data)

    def test_lost_source_even_with_identical_actor_coordinates(self):
        for row in self.rows:
            if row["mode"] not in ("empty_source", "foreign_source", "shared_target"):
                continue
            self.assertEqual((row["warp"], row["actor"], row["obj"]), (1, row["target"], row["target"]))
            control = self.controls[row["birth"], row["gate"], row["mode"]]
            store = Mock()
            store.load.return_value = guard.seq.encode_local_runtime_save(guard._fixture(control))
            expected = "occupied" if control.mode == "shared_target" else "source_missing"
            self.assertEqual(guard._try(store, control, row), expected)
            store.save.assert_not_called()

    def test_exact_type_direction_and_object_evidence(self):
        row = self.rows[0]
        control = self.controls[3, 0, "single"]
        store = Mock()
        store.load.return_value = guard.seq.encode_local_runtime_save(guard._fixture(control))
        for key, value in (("target_chain", [True]), ("target_chain", (1,)), ("flag12", True),
                           ("actor", row["start"]), ("mode", "head"), ("warp", 0), ("unknown", 1)):
            with self.subTest(key=key):
                self.assertEqual(guard._try(store, control, dict(row, **{key: value})), "unverified")
        changed = deepcopy(self.dialogue)
        changed["gates"][0]["rows"][0]["facing"] = 6
        with self.assertRaises(ValueError):
            guard._bind(changed, self.rows)
        with self.assertRaises(ValueError):
            guard._bind(self.dialogue, self.rows[:-1])
        store.save.assert_not_called()

    def test_wrong_staged_occupancy_and_load_errors_never_write(self):
        control = self.controls[3, 0, "single"]
        before = guard._fixture(control)
        wrong = replace(guard._fixture(control, landed=True), occupancy=before.occupancy)
        store = Mock()
        store.load.return_value = guard.seq.encode_local_runtime_save(before)
        with patch.object(guard, "_stage", return_value=wrong):
            self.assertEqual(guard._try(store, control, self.rows[0]), "draft_mismatch")
        store.load.side_effect = ValueError("malformed snapshot")
        self.assertEqual(guard._try(store, control, self.rows[0]), "read_failed")
        store.save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
