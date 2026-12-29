"""Synthetic event 2 text, callback lifetime and the real Tk controls."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from time import monotonic
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tools import stoneage_quest_two_dialog as dialog


def sample(action="接取"):
    return SimpleNamespace(title="合成示例", site=(1000, 57, 124),
                           body="保留正文\n\n  第二段 [测试] $name {占位}\n末行。\n",
                           hint="任务 2 · 向东前往另一站，交付编号 2415 的物品。", action=action)


def descendants(win):
    for child in win.winfo_children():
        yield child
        yield from descendants(child)


class DialogGuards(unittest.TestCase):
    def test_bad_input_never_constructs_window_or_reports_body(self):
        for changes, reference, confirm in (
                ({"site": (1000, True, 124)}, Mock(), Mock()), ({"site": [1, 2, 3]}, Mock(), Mock()),
                ({"site": (1, 2)}, Mock(), Mock()), ({"title": 2}, Mock(), Mock()),
                ({"body": b"not text"}, Mock(), Mock()), ({"body": "hidden\0body"}, Mock(), Mock()),
                ({"hint": None}, Mock(), Mock()), ({"action": "其他"}, Mock(), Mock()),
                ({"action": False}, Mock(), Mock()), ({}, "not a callback", Mock()),
                ({}, Mock(), "not a callback"), ({}, Mock(), None)):
            prompt = sample()
            vars(prompt).update(changes)
            with self.assertRaisesRegex(ValueError, "^invalid quest dialog data$"):
                dialog.show_dialog(None, prompt, reference=reference, confirm=confirm)
        with self.assertRaisesRegex(ValueError, "^invalid quest dialog data$"):
            dialog.show_dialog(None, object(), reference=Mock(), confirm=Mock())

    def test_old_or_reentrant_commands_are_inert(self):
        win, reference, confirm = Mock(), Mock(), Mock()
        close, inspect, choose = dialog._commands(win, reference, confirm)
        calls = []
        win.destroy.side_effect = lambda: (calls.append("closed"), choose(), inspect())
        confirm.side_effect = lambda: (calls.append("confirm"), choose(), close(), inspect())
        choose()
        choose()
        close()
        self.assertEqual(calls, ["closed", "confirm"])
        win.destroy.assert_called_once_with()
        confirm.assert_called_once_with()
        reference.assert_not_called()

    def test_external_destruction_and_close_retire_both_callbacks(self):
        for external in (True, False):
            win, reference, confirm = Mock(), Mock(), Mock()
            close, inspect, choose = dialog._commands(win, reference, confirm)
            on_destroy = next(c.args[1] for c in win.bind.call_args_list if c.args[0] == "<Destroy>")
            on_destroy(SimpleNamespace(widget=object()))
            inspect()
            if external:
                on_destroy(SimpleNamespace(widget=win))
            else:
                self.assertEqual(close(), "break")
            inspect()
            choose()
            reference.assert_called_once_with()
            confirm.assert_not_called()


class DialogTk(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.geometry("360x220+24+24")
        self.root.update()
        self.reference = Mock(return_value=None)
        self.confirm = Mock(return_value=None)

    def open_dialog(self, prompt):
        # Retain the original Python commands to model delayed calls even after
        # Tk has removed the button's Tcl command from the interpreter.
        callbacks = {}
        original = ttk.Button

        def capture(master, **kw):
            callbacks[kw["text"]] = kw["command"]
            return original(master, **kw)

        with patch.object(dialog.ttk, "Button", capture):
            win, text = dialog.show_dialog(self.root, prompt, reference=self.reference, confirm=self.confirm)
        self.root.update()
        buttons = {w.cget("text"): w for w in descendants(win) if isinstance(w, original)}
        return win, text, buttons, callbacks

    def test_verbatim_readonly_body_parameters_available_without_action(self):
        prompt = sample(None)
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            win, text, buttons, callbacks = self.open_dialog(prompt)
            self.assertIsNone(self.root.grab_current())
            self.assertEqual(str(win.transient()), str(self.root))
            self.assertLessEqual(win.winfo_width(), win.winfo_screenwidth())
            self.assertLessEqual(win.winfo_height(), win.winfo_screenheight())
            self.assertEqual(str(text.cget("state")), "disabled")
            self.assertFalse(text.tk.getboolean(text.cget("exportselection")))
            text.insert("end", "extra")
            text.delete("1.0", "1.end")
            self.assertEqual(text.get("1.0", "end-1c"), prompt.body)
            labels = [w.cget("text") for w in descendants(win) if isinstance(w, tk.Label)]
            for phrase in (prompt.title, prompt.hint, dialog.location(prompt.site)):
                self.assertIn(phrase, labels)
            self.assertEqual(set(buttons), {"查看原参数", "关闭"})
            buttons["查看原参数"].invoke()
            self.assertTrue(win.winfo_exists())
            buttons["关闭"].invoke()
            callbacks["查看原参数"]()
        self.assertNotIn("保留正文", output.getvalue())
        self.reference.assert_called_once_with()
        self.confirm.assert_not_called()
        self.assertFalse(win.winfo_exists())

    def test_both_actions_destroy_before_once_only_confirmation(self):
        for action in ("接取", "交付"):
            win, text, buttons, callbacks = self.open_dialog(sample(action))
            self.assertEqual(set(buttons), {"关闭", "查看原参数", action})
            self.confirm.reset_mock()
            self.reference.reset_mock()
            observed = []
            self.confirm.side_effect = lambda: observed.append(win.winfo_exists())
            text.event_generate("<Return>")
            self.root.update()
            buttons["查看原参数"].invoke()
            self.confirm.assert_not_called()
            buttons[action].invoke()
            callbacks[action]()
            callbacks["查看原参数"]()
            callbacks["关闭"]()
            self.assertEqual(observed, [0])
            self.confirm.assert_called_once_with()
            self.reference.assert_called_once_with()
            self.assertTrue(self.root.winfo_exists())

    def test_window_manager_close_button_and_external_destroy_cancel(self):
        for method in ("close", "wm", "external"):
            win, _, buttons, callbacks = self.open_dialog(sample())
            if method == "close":
                buttons["关闭"].invoke()
            elif method == "wm":
                win.tk.call(win.protocol("WM_DELETE_WINDOW"))
            else:
                win.destroy()
            callbacks["接取"]()
            self.assertFalse(win.winfo_exists())
        self.confirm.assert_not_called()
        self.reference.assert_not_called()

    def test_escape_from_text_only_dismisses_dialog(self):
        win, text, _, callbacks = self.open_dialog(sample("交付"))
        deadline = monotonic() + 3
        while monotonic() < deadline:
            self.root.update()
            if self.root.focus_get() is text:
                break
            if text.winfo_viewable():
                text.focus_force()
            self.root.after(15)
        self.assertIs(self.root.focus_get(), text)
        text.event_generate("<Escape>", when="tail")
        self.root.update()
        callbacks["交付"]()
        self.assertFalse(win.winfo_exists())
        self.assertTrue(self.root.winfo_exists())
        self.assertIsNone(self.root.grab_current())
        self.confirm.assert_not_called()
        self.reference.assert_not_called()
