from tests.test_stoneage_local_application_facade import _Stack, ROOT
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_map_world_desktop import MapWorldDesktop, SAVE_KEY
from tools.stoneage_singleplayer_domain import MapPosition
from pathlib import Path
from dataclasses import replace
from tempfile import TemporaryDirectory
from unittest.mock import Mock,patch
import unittest

class SaveDialogTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        profile = load_runtime_bootstrap_file(ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
        self.store = LocalFilesystemPersistenceStore(root)
        self.facade = LocalApplicationFacade(LocalRuntimeSessionCoordinator(
            stack=_Stack(profile), persistence=self.store))
        self.facade.save_game(SAVE_KEY, self.facade.new_game(1))
        self.original = self.store.load(SAVE_KEY)
        self.app = app = object.__new__(MapWorldDesktop)
        app.ready = app.dirty = True
        app.root, app.status = object(), Mock()
        app.facade = self.facade
        app.session = replace(self.facade.new_game(2), world_flags=frozenset({"quest:fixture:accepted"}))
        app.revision = None
        self.enterContext(patch("tools.stoneage_map_world_desktop.messagebox.askyesno",
                                return_value=True))

    def test_partial_display_cannot_save_candidate_or_start_nested_switch(self):
        app = self.app
        previous = app.session
        registry = app.facade.coordinator.occupancy_registry
        app.revision = revision = app.facade.save_revision(SAVE_KEY)
        app._pending_move = None
        app.pose_key, app.pose_index = "e", 2
        app.viewport, app.hometown, app.canvas = Mock(), Mock(), Mock()
        app.hometown.get.return_value = "3"
        app._prepare_frame = Mock(return_value=object())
        seen = []
        def present(session, frame, notice):
            app.session = session
            app.ready = True
            seen.append(session)
            if len(seen) == 1:
                app.save()
                app.resume()
                raise ValueError("rejected overlay")
        app._display = present
        with patch.object(type(self.store), "save", wraps=self.store.save) as write:
            app.new()
            write.assert_not_called()
        self.assertEqual(len(seen), 2)
        self.assertIsNot(seen[0], previous)
        self.assertIs(seen[1], previous)
        self.assertIs(app.session, previous)
        self.assertEqual(app.revision, revision)
        self.assertTrue(app.ready and app.dirty)
        self.assertFalse(app._switching)
        self.assertEqual((app.pose_key, app.pose_index), ("e", 2))
        self.assertIs(app.facade.coordinator.occupancy_registry, registry)
        self.assertEqual(self.store.load(SAVE_KEY), self.original)

    def test_changed_session_or_registry_cannot_take_over_a_pending_overwrite(self):
        a = self.app
        for action in ("switch", "equivalent", "close", "busy", "edit", "occupancy", "revision", "facade"):
            with self.subTest(action=action):
                a.ready, a.dirty, a.revision, a.facade = True, True, None, self.facade
                self.store.save(SAVE_KEY, self.original)
                a.session = self.facade.new_game(2)
                def change(*args, **kwargs):
                    if action == "switch":
                        a.session = self.facade.new_game(3)
                    elif action == "equivalent":
                        a.session = replace(a.session)
                    elif action == "close":
                        a.session = None
                    elif action == "busy":
                        a.ready = False
                    elif action == "edit":
                        a.session.player_state.character = replace(a.session.player_state.character, fields={"level": 7})
                    elif action == "occupancy":
                        self.facade.coordinator.occupancy_registry.register_character(
                            object_id="new", position=MapPosition(1, 1, 1),
                            overable=False, provenance="fixture")
                    elif action == "revision":
                        a.revision = "newer"
                    elif action == "facade":
                        a.facade = replace(self.facade)
                    return True
                with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", side_effect=change), \
                        patch.object(type(self.store), "save", wraps=self.store.save) as write:
                    a.save()
                    write.assert_not_called()
                self.assertEqual(self.store.load(SAVE_KEY), self.original)
                self.assertTrue(a.dirty)

    def test_noop_write_or_different_payload_does_not_clear_unsaved_progress(self):
        a = self.app
        for mode in ("ignore", "trailing", "missing"):
            with self.subTest(mode=mode):
                self.store.save(SAVE_KEY, self.original)
                a.dirty, a.revision = True, None
                save = self.store.save
                def unreliable(key, text):
                    if mode == "trailing":
                        save(key, text+"\n")
                    if mode == "missing":
                        self.store._slot_path(key).unlink()
                with patch.object(type(self.store), "save", side_effect=unreliable):
                    a.save()
                self.assertTrue(a.dirty)
                self.assertIsNone(a.revision)
                self.assertIn("存档失败", a.status.set.call_args.args[0])

    def test_overwrite_is_not_reentrant_and_same_bytes_can_be_saved(self):
        a = self.app
        def reenter(*args, **kwargs):
            a.save()
            return True
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", side_effect=reenter) as confirm, \
                patch.object(type(self.store), "save", wraps=self.store.save) as write:
            a.save()
            self.assertEqual(confirm.call_count, 1)
            self.assertEqual(write.call_count, 1)
        self.assertFalse(a.dirty)
        before = a.revision
        self.assertEqual(self.facade.continue_game(SAVE_KEY), a.session)
        a.dirty = True
        a.save()
        self.assertFalse(a.dirty)
        self.assertEqual(a.revision, before)
        self.assertEqual(before, self.facade.save_revision(SAVE_KEY))

    def test_occupancy_is_part_of_the_expected_bytes(self):
        a = self.app
        c = self.facade.coordinator
        a.save()
        saved = a.revision
        c.occupancy_registry.register_character(object_id="test", position=MapPosition(1, 1, 1),
                                                 overable=False, provenance="fixture")
        a.dirty = True
        with patch.object(type(self.store), "save", return_value=None):
            a.save()
        self.assertTrue(a.dirty)
        self.assertEqual(a.revision, saved)
        a.save()
        self.assertFalse(a.dirty)
        self.assertNotEqual(a.revision, saved)
        self.assertEqual(self.facade.continue_game(SAVE_KEY), a.session)
        self.assertIn("test", c.occupancy_registry.objects)
