"""Synthetic text and actual Tk widgets. No game assets, saves or live actors."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from time import monotonic
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from tools.stoneage_quest_journal_desktop import location
from tools.stoneage_quest_mine_message_desktop import show_note


def sample():
    return SimpleNamespace(title="合成示例", site=(10605, 42, 32),
                           text="第一行\n第二行\n\n  保留前导空格\n[示例] $name {段落}\n甲乙丙\n丁戊己\n最后一行。")


def descendants(parent):
    for child in parent.winfo_children():
        yield child
        yield from descendants(child)


class MineNoteInputTests(unittest.TestCase):
    def test_bad_data_or_string_command_fails_before_creating_a_window(self):
        for changes, reference in (({"site": (10605, True, 32)}, None), ({"text": b"not text"}, None),
                                   ({}, "not a Python callback")):
            note = sample()
            vars(note).update(changes)
            with self.assertRaisesRegex(ValueError, "^invalid mine note display data$"):
                show_note(None, note, reference=reference)


class MineNoteTk(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.geometry("360x220+24+24")
        self.root.update()

    def test_exact_text_no_grab_and_close_button_without_reference(self):
        note = sample()
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            win, text = show_note(self.root, note)
            self.root.update()
        self.assertNotIn(note.text.splitlines()[0], output.getvalue())
        self.assertEqual(str(win.transient()), str(self.root))
        self.assertIsNone(self.root.grab_current())
        self.assertIn(note.title, win.title())
        self.assertLessEqual(win.winfo_width(), win.winfo_screenwidth())
        self.assertLessEqual(win.winfo_height(), win.winfo_screenheight())
        self.assertEqual(str(text.cget("state")), "disabled")
        self.assertFalse(text.tk.getboolean(text.cget("exportselection")))
        self.assertGreaterEqual(int(text.tk.splitlist(text.cget("font"))[1]), 12)
        text.insert("end", "多余文字")
        text.delete("1.0", "1.end")
        self.assertEqual(text.get("1.0", "end-1c"), note.text)
        widgets = tuple(descendants(win))
        labels = [w.cget("text") for w in widgets if isinstance(w, tk.Label)]
        for phrase in (note.title, location(note.site), "原文查阅 · 空包分支", "不接取任务，不扣物或发奖"):
            self.assertIn(phrase, labels)
        self.assertFalse(any("99" in label or "石币" in label for label in labels))
        buttons = {w.cget("text"): w for w in widgets if isinstance(w, ttk.Button)}
        self.assertEqual(set(buttons), {"关闭"})
        buttons["关闭"].invoke()
        self.assertFalse(win.winfo_exists())
        self.assertTrue(self.root.winfo_exists())

    def test_reference_is_explicit_and_window_manager_close_is_inert(self):
        note = sample()
        note.text = "另一条合成文字。\n" * 7
        reference = Mock(return_value=None)
        win, text = show_note(self.root, note, reference=reference)
        self.root.update()
        buttons = {w.cget("text"): w for w in descendants(win) if isinstance(w, ttk.Button)}
        self.assertEqual(set(buttons), {"关闭", "查看原参数"})
        reference.assert_not_called()
        buttons["查看原参数"].invoke()
        reference.assert_called_once_with()
        self.assertEqual(text.get("1.0", "end-1c"), note.text)
        win.tk.call(win.protocol("WM_DELETE_WINDOW"))
        self.assertFalse(win.winfo_exists())
        reference.assert_called_once_with()

    def test_nine_fields_have_a_reading_order_label_without_reply_buttons(self):
        note=sample()
        note.parts=9
        note.text="\n\n".join(f"测试段落 {i}" for i in range(9))
        win, text = show_note(self.root,note)
        self.root.update()
        labels = [w.cget("text") for w in descendants(win) if isinstance(w, tk.Label)]
        self.assertTrue(any("按文件顺序" in s and "原版翻页顺序待核" in s for s in labels))
        self.assertEqual(text.get("1.0","end-1c"),note.text)
        self.assertEqual(str(text.cget("state")),"disabled")
        self.assertEqual([w.cget("text") for w in descendants(win) if isinstance(w,ttk.Button)],["关闭"])

    def test_escape_from_text_closes_only_the_note(self):
        reference = Mock(return_value=None)
        win, text = show_note(self.root, sample(), reference=reference)
        # A synthetic key requires a mapped, focused widget on both platforms.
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
        self.assertFalse(win.winfo_exists())
        self.assertTrue(self.root.winfo_exists())
        self.assertIsNone(self.root.grab_current())
        reference.assert_not_called()


if __name__ == "__main__":
    unittest.main()
