"""Read-only event 2 F6 checks using synthetic items and temporary saves."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tests.test_stoneage_quest_two_runtime import setup_pack
from tools import stoneage_quest_two_journal as journal
from tools import stoneage_quest_two_runtime as event
from tools import stoneage_quest_two_station_walk as trial
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import MapWorldDesktop, SAVE_KEY
from tools.stoneage_quest_courier_journal import entries
from tools.stoneage_quest_exchange_guide import entries as exchanges
from tools.stoneage_quest_journal_desktop import JournalDialog, location, two_lines
from tools.stoneage_singleplayer_domain import InventorySlot, MapPosition, PlayerState


def actors(pack, facade, home):
    start = replace(facade.new_game(home), player_position=MapPosition(*trial.STARTS[home]))
    first = event.ORIGIN[home]
    binding = pack.quest_exchange_transactions.two
    source = replace(start, player_position=MapPosition(*event.STANDS[first][0]))
    active = event.transition(binding, source, first, "接取")
    target = replace(active, player_position=MapPosition(*event.STANDS[43-first][0]))
    done = event.transition(binding, target, 43-first, "交付")
    return start, active, done


def fields(session, **changes):
    player = session.player_state
    character = PlayerState({**player.character.fields, **changes})
    return replace(session, player_state=replace(player, character=character))


class Progress(unittest.TestCase):
    def setUp(self):
        self.pack = setup_pack()
        self.facade = FixtureFacade(Path(self.enterContext(TemporaryDirectory())))

    def test_both_routes_match_directed_public_gates_stands_and_speakers(self):
        physical = {r["placement"]: r for r in trial.geometry_rows(trial.geometry())}
        self.assertEqual(trial.ROUTES, {(1, 22): (4054,), (2, 21): (4184,),
                                       (1, 21): (861, 866), (2, 22): (870, 856)})
        for home in (1, 2):
            start = actors(self.pack, self.facade, home)[0]
            other = replace(start, player_position=MapPosition(300, 10, 10))
            row = journal.entry(self.pack, other)
            self.assertEqual(row.position, (300, 10, 10))
            text = "\n".join(line for line, _ in two_lines(row))
            self.assertIn(location(row.position), text)
            previous = trial.STARTS[home]
            for n, (origin, gates, stop) in zip((event.ORIGIN[home], 43-event.ORIGIN[home]), row.route, strict=True):
                self.assertEqual(previous, origin)
                links = [physical[ref] for ref in trial.ROUTES[home, n]]
                self.assertTrue(all(not r["timed"] for r in links))
                self.assertEqual(gates, tuple((r["source"], r["target"]) for r in links))
                for pair in gates:
                    for point in pair:
                        self.assertIn(location(point), text)
                site = self.pack.quest_exchange_transactions.two.people[n].site
                self.assertEqual(stop.site, (site.floor, site.x, site.y))
                self.assertEqual(stop.stand, trial.STANDS[n][0])
                self.assertIn(location(stop.site), text)
                self.assertIn(location(stop.stand), text)
                self.assertIn("面向北侧" if n == 21 else "面向东侧", text)
                previous = stop.stand

    def test_detached_progress_survives_save_without_prompts_or_evidence_loads(self):
        for home in (1, 2):
            snapshots = actors(self.pack, self.facade, home)
            for name, state in zip(("可接取", "进行中", "已完成"), snapshots, strict=True):
                self.facade.save_game("two", state)
                loaded = self.facade.continue_game("two")
                old = encode(loaded)
                revision = self.facade.save_revision("two")
                with patch.object(event, "stations", side_effect=AssertionError), \
                        patch.object(event, "transition", side_effect=AssertionError), \
                        patch.object(event, "prompt", side_effect=AssertionError), \
                        patch.object(trial, "geometry", side_effect=AssertionError), \
                        patch.object(self.facade, "save_game", side_effect=AssertionError):
                    row = journal.entry(self.pack, loaded)
                    text = "\n".join(line for line, _ in two_lines(row))
                self.assertEqual(row.status, name)
                self.assertEqual(len(row.route), 2 if name == "可接取" else 1)
                self.assertEqual((row.origin.item, row.target.item), (2416-home, 2413+home))
                self.assertIn("同号物品不能替代", text)
                self.assertIn(str(row.origin.item), text)
                self.assertNotIn("fixture", text+repr(row))
                self.assertNotIn("quest:2:", text+repr(row))
                self.assertEqual(encode(loaded), old)
                self.assertEqual(self.facade.save_revision("two"), revision)
                self.assertEqual(self.facade.store.load(SAVE_KEY), "preserved")

    def test_only_exact_item_balance_and_quest_flags_qualify(self):
        start, active, done = actors(self.pack, self.facade, 1)
        self.assertEqual(journal.entry(self.pack, fields(start, gold=1_000_000)).status, "可接取")
        unit = active.player_state.inventory[InventorySlot(0)]
        unrelated = replace(unit, view={"ordinary_reference_only": True})
        wrong_item = replace(active, player_state=replace(active.player_state, inventory={unit.slot: unrelated}))
        for state in (fields(start, gold=99), fields(start, level=True), fields(start, transmigrations=1),
                      fields(done, gold=9_999_700), wrong_item, replace(active, world_flags=frozenset()),
                      replace(active, world_flags=active.world_flags | {"other"})):
            row = journal.entry(self.pack, state)
            self.assertEqual(row.status, "条件不齐")
            self.assertEqual(row.route, ())
            text = "\n".join(s for s, _ in two_lines(row))
            self.assertIn("请保留开局余额。当前单机版核对默认开局 1000 万和创建草稿 100 万", text)
            self.assertNotIn("入口", text)

    def test_foreign_or_unbound_context_does_not_replace_existing_pages(self):
        start = self.facade.new_game(1)
        for state in (self.facade.new_game(3), self.facade.new_game(4), replace(start, contract_id="other")):
            self.assertIsNone(journal.entry(self.pack, state))
        adapter = self.pack.quest_exchange_transactions
        with patch.object(adapter, "two", None):
            self.assertIsNone(journal.entry(self.pack, start))
            self.assertEqual(len(entries(self.pack, start)), 12)
            self.assertEqual(len(exchanges(self.pack, start)), 12)
        with patch.dict(self.pack.exchanges[(event.CREATE, 0)], graphic=16027.0):
            self.assertIsNone(journal.entry(self.pack, start))
        reg = self.pack.live_gate.registry_provider()
        actor = adapter.two.people[21].actor
        reg.upsert(replace(actor, object_id="other"))
        self.assertIsNone(journal.entry(self.pack, start))

    def test_desktop_f6_recomputes_the_current_snapshot_and_preserves_session(self):
        app = object.__new__(MapWorldDesktop)
        app.facade, app.npc_visuals = self.facade, self.pack
        app.journal_button, app.canvas, app.root = object(), Mock(), Mock()
        app.root.grab_current.return_value = None
        app._journal_open, app.ready, app.dirty = False, True, True
        with patch("tools.stoneage_quest_journal_desktop.JournalDialog") as dialog:
            for state in actors(self.pack, self.facade, 2):
                app.session = state
                old = encode(state)
                self.assertEqual(app.show_journal(), "break")
                self.assertIs(app.session, state)
                self.assertEqual(encode(state), old)
                self.assertFalse(app._journal_open)
                self.assertTrue(app.dirty)
            self.assertEqual([c.kwargs["two"].status for c in dialog.call_args_list],
                             ["可接取", "进行中", "已完成"])
            self.assertTrue(all(len(c.args[1]) == len(c.kwargs["exchanges"]) == 12 for c in dialog.call_args_list))


class JournalTk(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.geometry("360x220+24+24")
        self.root.update()
        self.pack = setup_pack()
        self.facade = FixtureFacade(Path(self.enterContext(TemporaryDirectory())))

    def test_task_page_preserves_room_and_guide_filters_selection_and_route(self):
        state = actors(self.pack, self.facade, 2)[1]
        before = encode(state)
        row = journal.entry(self.pack, state)
        win = JournalDialog(self.root, entries(self.pack, state), dirty=True,
                            exchanges=exchanges(self.pack, state), two=row)
        self.addCleanup(win.destroy)
        win.deiconify()
        self.root.update()
        for guide in (False, True):
            if guide:
                win.guide_button.invoke()
                win.query.set("1012")
            else:
                win._buttons["当前相关"].invoke()
            self.root.update()
            (win.route_button if guide else win.room_button).invoke()
            previous = win.table.selection(), win.title(), win.detail.get("1.0", "end")
            self.assertIn("进行中", win.two_button.cget("text"))
            win.two_button.invoke()
            self.root.update()
            self.assertTrue(win.in_two)
            self.assertEqual(str(win.two_detail.cget("state")), "disabled")
            self.assertIn("尚未存档", win.summary_label.cget("text"))
            self.assertIn("2414", win.two_detail.get("1.0", "end"))
            self.assertIn(location((100, 706, 487)), win.two_detail.get("1.0", "end"))
            win.two_button.invoke()
            self.root.update()
            self.assertFalse(win.in_two)
            self.assertEqual((win.table.selection(), win.title(), win.detail.get("1.0", "end")), previous)
            self.assertEqual(win.query.get(), "1012" if guide else "")
            self.assertEqual(win.last_filter, "当前相关")
        self.assertEqual(encode(state), before)
        self.assertEqual(self.facade.store.load(SAVE_KEY), "preserved")

    def test_unsupported_birth_keeps_the_two_original_pages(self):
        state = self.facade.new_game(3)
        win = JournalDialog(self.root, entries(self.pack, state), dirty=False,
                            exchanges=exchanges(self.pack, state), two=journal.entry(self.pack, state))
        self.addCleanup(win.destroy)
        self.assertIsNone(win.two_button)
        win.guide_button.invoke()
        self.assertTrue(win.in_guide)
        self.assertEqual(len(win.visible), 12)
