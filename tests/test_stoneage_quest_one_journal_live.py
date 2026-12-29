"""Exercise the joint's real event 1 actions and saves with synthetic widget commands."""
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_one_runtime import setup_pack
from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tests.test_stoneage_quest_two_journal_live import Journal, widget
from tools import stoneage_quest_exchange_joint_smoke as joint
from tools import stoneage_quest_journal_desktop as desktop
from tools import stoneage_quest_one_joint as positions
from tools import stoneage_quest_one_journal_live as trial
from tools import stoneage_quest_one_runtime as event
from tools.stoneage_map_world_desktop import MapWorldDesktop, SAVE_KEY
from tools.stoneage_singleplayer_domain import MapPosition


def dialog(root, prompt, *, reference, confirm):
    win, text = Mock(), widget(state="disabled")
    text.get.return_value = prompt.body
    buttons = []
    for label, action in (("关闭", None), ("查看原参数", reference), (prompt.action, confirm)):
        if label:
            button = widget(text=label)
            button.winfo_class.return_value = "TButton"
            button.winfo_children.return_value = ()
            button.invoke.side_effect = action
            buttons.append(button)
    win.winfo_children.return_value = buttons
    win.winfo_exists.return_value = False
    return win, text


class OneJournalLive(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.pack = setup_pack()
        self.facade = FixtureFacade(Path(self.temp.name))
        self.facade.coordinator.occupancy_registry = self.pack.live_gate.registry_provider()
        app = self.app = object.__new__(MapWorldDesktop)
        app.root, app.canvas, app.status, app.summary = Mock(), Mock(), Mock(), Mock()
        app.root.grab_current.return_value = None
        app.root.bind.return_value = "bound"
        app.journal_button = object()
        app.facade, app.npc_visuals = self.facade, self.pack
        app.ready, app._journal_open, app.dirty, app.pose_key = True, False, False, "e"
        app.session = replace(self.facade.new_game(3), player_position=MapPosition(*event.STANDS[1][0]))
        app.npc_visible_keys = {self.pack.quest_exchange_transactions.one.people[1].site.key}
        self.enterContext(patch.object(desktop, "JournalDialog", Journal))
        self.enterContext(patch("tools.stoneage_quest_two_dialog.show_one", dialog))

    def check(self):
        return trial.check(self.app, 3, "ready", workspace=self.temp)

    def test_two_position_trips_and_eight_read_only_views(self):
        def visit(app, pack, key, point):
            app.npc_visible_keys = {key}

        output = StringIO()
        with patch.object(joint, "_show_site", visit), redirect_stdout(output), \
                patch.object(trial, "check", wraps=trial.check) as seen:
            result = positions.verify(self.app, self.facade, self.pack, self.temp)
        self.assertEqual(result, dict(contacts=6, declines=6, save_reloads=6, repeat_refusals=6,
                         walked_routes=0, births=2, configured_balance_trials=2, wallet_changes=0,
                         requests=2, receipts=2, deliveries=2))
        self.assertEqual([(c.args[1], c.args[2]) for c in seen.call_args_list],
                         [(h, p) for h in (3, 4) for p in ("ready", "active", "carrying", "completed")])
        self.assertEqual(json.loads(output.getvalue()), {"one_journal_views": dict(
            directions=2, views=8, before_accept=2, after_accept_readbacks=2, after_receive_readbacks=2,
            after_delivery_readbacks=2, list_returns=8, session_changes=0, save_writes=0)})
        self.assertEqual(self.facade.store.load(SAVE_KEY), "preserved")
        self.assertFalse(self.app._journal_open or self.app.dirty)

    def test_walk_action_does_not_request_a_position_journal(self):
        with patch.object(trial, "check", side_effect=AssertionError):
            loaded = positions.act(self.app, 3, "request")
        self.assertIs(loaded, self.app.session)
        self.assertIsNone(self.facade.save_revision("one-position-3-request"))
        with self.assertRaisesRegex(ValueError, "readback sequence"):
            trial.check(self.app, 3, "active", workspace=self.temp)

    def test_missing_page_wrong_direction_or_lost_filter_fails(self):
        original = Journal._build_task_page

        def corrupt(view, lines):
            page, text = original(view, lines)
            text.get.return_value = text.get.return_value.replace("入口   地图 200", "错误入口")
            return page, text

        with patch.object(Journal, "_build_task_page", corrupt), self.assertRaisesRegex(ValueError, "stop"):
            self.check()
        with patch.object(self.app, "show_journal", return_value="break"), self.assertRaisesRegex(ValueError, "missing"):
            self.check()
        toggle = Journal.toggle_one

        def reset(view):
            toggle(view)
            if not view.in_one:
                view.last_filter = "全部"

        with patch.object(Journal, "toggle_one", reset), self.assertRaisesRegex(ValueError, "selection"):
            self.check()
        with self.assertRaises(ValueError):
            trial.summary([(3, "ready")] * 8)

    def test_attempted_save_and_task_token_drift_are_not_read_only(self):
        def write(*args):
            self.facade.store.save(SAVE_KEY, "unexpected")

        original = trial._inspect

        def reset(*args):
            original(*args)
            self.pack.quest_exchange_transactions.one_token = object()

        with patch.object(trial, "_inspect", write), self.assertRaisesRegex(AssertionError, "unexpected"):
            self.check()
        self.assertEqual(self.facade.store.load(SAVE_KEY), "preserved")
        with patch.object(trial, "_inspect", reset), self.assertRaisesRegex(ValueError, "changed progress"):
            self.check()
