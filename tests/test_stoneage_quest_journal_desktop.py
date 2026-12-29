"""Public temporary sessions and real Tk. No archived dialogue or player files."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import patch

from tests.test_stoneage_local_application_facade import _Stack, ROOT
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_runtime_core import encode_local_runtime_session, load_runtime_bootstrap_file
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_quest_courier_journal import entries
from tools.stoneage_quest_journal_desktop import JournalDialog, filtered, first_selection, location
from tools import stoneage_quest_request_courier_roundtrip as lab


def sample():
    pack = lab.bind_fixture()
    pack.texts = {}
    issuer, receiver = lab.routes(pack)[0]
    state = lab.start(issuer, 1, 1, 100)
    parcel = lab.attempt(lab.grant.receive, pack, state, lab.offer(pack, issuer, state), "received")
    at_receiver = lab.near(parcel, receiver)
    accepted = lab.attempt(lab.runtime.accept, pack, at_receiver,
                           lab.offer(pack, receiver, at_receiver), "accepted")
    return pack, accepted, receiver


class JournalFilters(unittest.TestCase):
    def test_genuine_carried_parcel_selected_before_acceptance_after_reload(self):
        pack = lab.bind_fixture()
        for issuer, receiver in lab.routes(pack):
            for wallet in (100, 10000000):
                state = lab.start(issuer, 1, 1, wallet)
                parcel = lab.attempt(lab.grant.receive, pack, state,
                                     lab.offer(pack, issuer, state), "received")
                saved = lab.encode(parcel)
                restored = lab.decode(saved)
                rows = entries(pack, restored)
                chosen = rows[first_selection(rows)]
                self.assertTrue(chosen.carried)
                self.assertFalse(chosen.accepted)
                self.assertEqual(chosen.status, "未接取" if wallet == 100 else "石币超限")
                self.assertEqual(chosen.recipient, (receiver["floor"], receiver["x"], receiver["y"]))
                self.assertEqual(lab.encode(restored), saved)

    def test_selected_delivery_comes_first_without_altering_the_save(self):
        pack, state, receiver = sample()
        before = encode_local_runtime_session(state)
        rows = entries(pack, state)
        self.assertEqual(len(rows), 12)
        index = first_selection(rows)
        self.assertEqual(rows[index].recipient, (receiver["floor"], receiver["x"], receiver["y"]))
        self.assertIn(rows[index], filtered(rows, "当前相关"))
        self.assertEqual(filtered(rows, "已接取"), (rows[index],))
        self.assertEqual(filtered(rows, "已完成"), ())
        self.assertIsNone(first_selection(()))
        with self.assertRaises(ValueError):
            filtered(rows, "unknown")
        self.assertEqual(encode_local_runtime_session(state), before)
        done = lab.attempt(lab.runtime.submit, pack, state, lab.offer(pack, receiver, state), "completed")
        updated = entries(pack, lab.decode(lab.encode(done)))
        self.assertEqual(len(filtered(updated, "已完成")), 1)
        self.assertNotIn(updated[index], filtered(updated, "当前相关"))
        self.assertEqual(filtered(updated, "已接取"), ())


class JournalTk(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.pack, self.state, self.receiver = sample()
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        profile = load_runtime_bootstrap_file(ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
        self.facade = LocalApplicationFacade(LocalRuntimeSessionCoordinator(
            stack=_Stack(profile), persistence=LocalFilesystemPersistenceStore(self.folder)))

    def test_menu_scope_and_missing_data(self):
        normal = MapWorldDesktop(self.root, self.facade, None, size=(240,160))
        self.assertIsNone(normal.journal_button)
        self.assertEqual(normal.legacy_button.winfo_manager(), "pack")
        self.assertFalse(self.root.bind("<F6>"))
        self.pack.quest_runtime_enabled = False
        npc = MapWorldDesktop(self.root, self.facade, None, size=(240,160),
                              allow_legacy=False, npc_visuals=self.pack)
        self.assertIsNone(npc.journal_button)
        self.assertEqual(str(npc.legacy_button.cget("state")), "disabled")
        self.assertFalse(self.root.bind("<F6>"))

    def test_real_dialog_filtering_selection_and_read_only_controls(self):
        rows = entries(self.pack, self.state)
        dialog = JournalDialog(self.root, rows, dirty=False)
        self.addCleanup(dialog.destroy)
        dialog.deiconify()
        self.root.update()
        self.assertIn("已接取 1", dialog.summary)
        self.assertEqual(len(dialog.table.get_children()), 12)
        self.assertEqual(str(dialog.detail.cget("state")), "disabled")
        for label in ("已接取", "已完成", "当前相关", "全部"):
            dialog._buttons[label].invoke()
            self.root.update()
            visible = filtered(rows, label)
            self.assertEqual(len(dialog.table.get_children()), len(visible))
            if not visible:
                self.assertIn("暂无记录", dialog.title_text.get())
                self.assertNotIn("收件", dialog.detail.get("1.0", "end"))
            for i, row in enumerate(visible):
                dialog.table.selection_set(str(i))
                self.root.update()
                self.assertEqual(dialog.title_text.get(), row.status)
                text = dialog.detail.get("1.0", "end")
                self.assertIn(location(row.recipient), text)
                self.assertIn(row.requirement, text)
                self.assertEqual("已携带" in text, row.carried)
                self.assertIn(row.guidance, text)
                self.assertEqual("发件   " in text, row.sender is not None)
                self.assertNotIn("quest:courier", text)
        self.assertFalse(list(self.folder.iterdir()))

    def test_toolbar_opens_once_and_recomputes_after_delivery(self):
        app = MapWorldDesktop(self.root, self.facade, None, size=(240,160),
                              allow_legacy=False, npc_visuals=self.pack)
        self.assertTrue(self.root.bind("<F6>"))
        self.assertEqual(app.legacy_button.winfo_manager(), "")
        self.assertEqual(str(app.journal_button.cget("state")), "disabled")
        app.session = self.state
        app.dirty = True
        app._controls(True)
        self.assertEqual(str(app.journal_button.cget("state")), "normal")
        opened = []
        testcase = self
        def inspect(dialog):
            opened.append(dialog.summary)
            testcase.assertEqual(app.show_journal(), "break")
            dialog.destroy()
        with patch.object(JournalDialog, "show", inspect):
            before = encode_local_runtime_session(self.state)
            app.journal_button.invoke()
            self.assertEqual(encode_local_runtime_session(app.session), before)
            self.assertTrue(app.dirty)
            self.assertIsNone(app.revision)
            app.session = lab.attempt(lab.runtime.submit, self.pack, self.state,
                                      lab.offer(self.pack, self.receiver, self.state), "completed")
            app.show_journal()
            app._controls(False)
            app.show_journal()
            app._controls(True)
            with patch.dict(self.pack.quest_references, {}, clear=True):
                app.show_journal()
                self.assertIn("无法核对", app.status.get())
        self.assertEqual(len(opened), 2)
        self.assertIn("已完成 0 / 12", opened[0])
        self.assertIn("已完成 1 / 12", opened[1])
        self.assertFalse(list(self.folder.iterdir()))

    def test_real_modal_dismissal_releases_grab(self):
        self.root.deiconify()
        self.root.update()
        dialog = JournalDialog(self.root, entries(self.pack, self.state), dirty=True)
        observed = []
        def close():
            observed.append(self.root.grab_current() is dialog)
            dialog.dismiss()
        self.root.after(70, close)
        dialog.show()
        self.assertEqual(observed, [True])
        self.assertIsNone(self.root.grab_current())
        self.assertFalse(list(self.folder.iterdir()))
