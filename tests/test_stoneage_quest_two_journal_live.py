"""Joint F6 coverage with synthetic widgets, actors, transitions and real temporary saves."""
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tests.test_stoneage_quest_two_runtime import setup_pack
from tools import stoneage_quest_exchange_joint_smoke as joint
from tools import stoneage_quest_journal_desktop as desktop
from tools import stoneage_quest_two_joint as positions
from tools import stoneage_quest_two_journal_live as trial
from tools import stoneage_quest_two_runtime as event
from tools.stoneage_map_world_desktop import MapWorldDesktop, SAVE_KEY
from tools.stoneage_singleplayer_domain import MapPosition


def widget(**values):
    w = Mock()
    w.configure.side_effect = values.update
    w.cget.side_effect = values.__getitem__
    return w


class Journal:
    """Headless substitute for the Tcl layer only, using the actual page toggle and lines."""
    toggle_one = desktop.JournalDialog.toggle_one
    toggle_two = desktop.JournalDialog.toggle_two
    _show_task = desktop.JournalDialog._show_task

    def __init__(self, parent, entries, *, dirty, exchanges, two, one):
        self.rows, self.exchanges, self.two, self.one = entries, exchanges, two, one
        self.pages, self.footer, self.guide_button = Mock(), Mock(), Mock()
        self.footer.winfo_children.return_value = [widget(text="关闭"), widget(text="仅供查阅。")]
        self._save_label = "进度尚未存档" if dirty else "当前角色进度"
        self.in_one = self.in_two = self.in_guide = False
        self.caption = "任务记录 · 四村委托"
        self.heading_label, self.summary_label = widget(text="四村委托"), widget(text="当前委托")
        self.table, self.detail = Mock(), Mock()
        self.table.get_children.return_value = ("0", "1", "2", "3")
        self.table.selection_set.side_effect = lambda value: setattr(self.table.selection, "return_value", (value,))
        self._buttons = {"当前相关": Mock()}
        self._buttons["当前相关"].invoke.side_effect = lambda: setattr(self, "last_filter", "当前相关")
        self.one_detail = self.two_detail = self.one_button = self.two_button = None
        if one is not None:
            self.one_button = widget(text=f"1 号任务 · {one.status}")
            self.one_button.invoke.side_effect = self.toggle_one
        if two is not None:
            self.two_button = widget(text=f"2 号任务 · {two.status}")
            self.two_button.invoke.side_effect = self.toggle_two
        self.destroy = Mock()

    def title(self, value=None):
        if value:
            self.caption = value
        return self.caption

    def _show_selected(self):
        self.detail.get.return_value = "合成详情" + self.table.selection()[0]

    def _build_task_page(self, lines):
        text = widget(state="disabled")
        text.get.return_value = "".join(line+"\n" for line, _ in lines)
        return Mock(), text

    def show(self):
        raise AssertionError("blocking journal presentation")


class TwoJournalLive(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.pack = setup_pack()
        self.facade = FixtureFacade(Path(self.temp.name))
        self.facade.coordinator.occupancy_registry = self.pack.live_gate.registry_provider()
        app = self.app = object.__new__(MapWorldDesktop)
        app.root, app.canvas, app.status = Mock(), Mock(), Mock()
        app.root.grab_current.return_value = None
        app.root.bind.return_value = "bound"
        app.journal_button = object()
        app.facade, app.npc_visuals = self.facade, self.pack
        app.ready, app._journal_open, app.dirty = True, False, False
        app.session = replace(self.facade.new_game(1), player_position=MapPosition(*event.STANDS[22][0]))
        self.enterContext(patch.object(desktop, "JournalDialog", Journal))

    def check(self):
        return trial.check(self.app, 1, "available", workspace=self.temp)

    def test_both_directions_with_real_readbacks_and_separate_numeric_output(self):
        def visit(app, pack, key, point):
            app.npc_visible_keys = {key}

        def act(app, pack, at, number, action):
            app.session = event.transition(pack.quest_exchange_transactions.two, at, number, action)
            self.assertIsNotNone(app.session)
            app.dirty = True
            return app.session

        output = StringIO()
        with patch.object(joint, "_show_site", visit), patch.object(positions, "interact", act), \
                patch.object(trial, "check", wraps=trial.check) as seen, redirect_stdout(output):
            result = positions.verify(self.app, self.facade, self.pack, self.temp)
        self.assertEqual(result, dict(contacts=8, declines=8, save_reloads=8, repeat_refusals=8,
                         walked_routes=0, directions=2, draft_balance_trials=2,
                         configured_balance_trials=2, wallet_changes=0))
        self.assertEqual([(c.args[1], c.args[2]) for c in seen.call_args_list],
                         [(h, p) for h in (1, 2) for p in ("available", "active", "completed")])
        self.assertEqual(json.loads(output.getvalue()), {"two_journal_views": dict(
            directions=2, views=6, before_accept=2, after_accept_readbacks=2,
            after_delivery_readbacks=2, list_returns=6, session_changes=0, save_writes=0)})
        self.assertEqual(self.facade.store.load(SAVE_KEY), "preserved")
        self.assertFalse(self.app._journal_open or self.app.dirty)

    def test_missing_binding_or_no_dialog_is_a_failure(self):
        with patch.object(self.app.root, "bind", return_value=""), self.assertRaisesRegex(ValueError, "context"):
            self.check()
        with patch.object(self.app, "show_journal", return_value="break"), self.assertRaisesRegex(ValueError, "missing"):
            self.check()
        with self.assertRaises(ValueError):
            trial.summary([(1, "active")]*6)

    def test_wrong_text_editable_page_or_lost_selection_cannot_pass(self):
        def corrupt(view, lines):
            page, text = original(view, lines)
            text.get.return_value = "错误位置"
            return page, text

        def editable(view, lines):
            page, text = original(view, lines)
            text.configure(state="normal")
            return page, text

        def reset(view):
            toggle(view)
            if not view.in_two:
                view.table.selection_set("0")

        original, toggle = Journal._build_task_page, Journal.toggle_two
        for method, bad in (("_build_task_page", corrupt), ("_build_task_page", editable), ("toggle_two", reset)):
            with patch.object(Journal, method, bad), self.assertRaises(ValueError):
                self.check()
            self.assertFalse(self.app._journal_open)

    def test_writes_are_blocked_and_equal_session_replacement_is_detected(self):
        original = trial._inspect

        def write(*args):
            self.facade.store.save(SAVE_KEY, "unexpected")

        def swap(*args):
            original(*args)
            self.app.session = replace(self.app.session)

        with patch.object(trial, "_inspect", write), self.assertRaisesRegex(AssertionError, "unexpected"):
            self.check()
        self.assertEqual(self.facade.store.load(SAVE_KEY), "preserved")
        with patch.object(trial, "_inspect", swap), self.assertRaisesRegex(ValueError, "changed progress"):
            self.check()
