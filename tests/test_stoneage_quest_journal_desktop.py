"""Public temporary sessions and real Tk. No archived dialogue or player files."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from tests.test_stoneage_local_application_facade import _Stack, ROOT
from tests.test_stoneage_map_world_desktop import FixtureViewport
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_runtime_core import encode_local_runtime_session, load_runtime_bootstrap_file
from tools.stoneage_map_world_desktop import MapWorldDesktop, SAVE_KEY
from tools.stoneage_quest_courier_journal import entries
from tools.stoneage_quest_courier_doors import door_for
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_quest_journal_desktop import (
    JournalDialog, filtered, first_selection, location, station_route_lines, ticket_route_lines,
)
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
    def test_station_directions_show_ordered_gates_one_level_reference_or_only_the_stand(self):
        from tests.test_stoneage_quest_first_counter import combined_pack
        from tools.stoneage_quest_exchange_guide import entries as guide_entries
        from tools.stoneage_quest_exchange_runtime import CONTRACT
        pack = combined_pack()
        _, original, _ = sample()
        for home in range(1, 5):
            state = replace(original, contract_id=CONTRACT, hometown_ordinal=home,
                            player_position=MapPosition(1, 0, 0))
            rows = guide_entries(pack, state)
            self.assertEqual(sum(r.station is not None for r in rows), 4)
            for row in rows:
                text = "\n".join(line for line, _ in station_route_lines(row))
                path = row.station
                if not path:
                    self.assertFalse(text)
                    continue
                self.assertIn(location(path.stand), text)
                self.assertIn(location(row.site), text)
                self.assertFalse(any(t in text for t in ("当前位置", location((1, 0, 0)), "石币", "下一站")))
                if home not in path.origins:
                    self.assertIn("暂时无法核实", text)
                    self.assertFalse(any(t in text for t in ("落点", "传送人物", "出村", "实走")))
                    continue
                self.assertIn(f"第 {home} 村出发屋", text)
                sequence = path.approach + ((path.level,) if path.level else ()) + path.interior
                rest = text
                for pair in sequence:
                    for p in pair:
                        self.assertIn(location(p), rest)
                        rest = rest.split(location(p), 1)[1]
                self.assertIn(location(path.stand), rest)
                if path.level:
                    self.assertIn("等级条件传送（参考）", text)
                    self.assertIn("上下左右", text)
                    self.assertIn(f"实走 {path.final_steps} 步", text)
                    self.assertIn("面向东侧", text)
                elif row.site[0] == 3305:
                    self.assertIn("原地交谈", text)
                    self.assertIn("回村", text)
                else:
                    self.assertIn("实走 3 步", text)

    def test_ticket_text_keeps_every_gate_in_order_without_inventing_a_current_position(self):
        from tests.test_stoneage_quest_first_counter import combined_pack
        from tools.stoneage_map_world_start import player_state
        from tools.stoneage_quest_exchange_guide import entries as guide_entries, item_list
        from tools.stoneage_quest_exchange_runtime import CONTRACT
        from tools.stoneage_quest_ticket_directions import gates
        _, state, _ = sample()
        actor = replace(state, contract_id=CONTRACT, player_state=player_state(1, initial_stone=10_000_000),
                        player_position=MapPosition(1, 0, 0), world_flags=frozenset())
        rows = guide_entries(combined_pack(), actor)
        self.assertEqual(len(rows), 12)
        for row in rows:
            lines = ticket_route_lines(row)
            if not row.ticket:
                self.assertEqual(lines, ())
                continue
            text = "\n".join(t for t, _ in lines)
            self.assertIn("从出发屋", text)
            self.assertIn("面向东侧", text)
            self.assertIn("现场确认", text)
            self.assertFalse(any(word in text for word in ("当前位置", location((1, 0, 0)), "石币", "已通行")))
            home = row.site[0] // 1000
            self.assertEqual("下一站" in text, home in (1, 2))
            self.assertEqual(text.count("落点"), 6 if home in (1, 2) else 2)
            rest = text
            for i, leg in enumerate(row.route):
                if i:
                    self.assertIn(item_list(leg.offer.inputs), rest)
                    self.assertIn(item_list(leg.offer.outputs), rest)
                for source, landing in gates(home, crossing=bool(i)):
                    for point in (source, landing):
                        self.assertIn(location(point), rest)
                        rest = rest.split(location(point), 1)[1]
                self.assertIn(location(leg.counter), rest)
                rest = rest.split(location(leg.counter), 1)[1]

    def test_birth_and_exterior_focus_uses_source_door_without_overriding_carried_parcel(self):
        pack = lab.bind_fixture()
        for ordinal, (issuer, receiver) in enumerate(lab.routes(pack), 1):
            state = lab.start(issuer, ordinal, 1, 10000000)
            for location_id in (ordinal*1000+6, ordinal*1000, issuer["floor"]):
                actor = replace(state, player_position=MapPosition(location_id, 1, 1))
                rows = entries(pack, actor)
                selected = rows[first_selection(rows)]
                self.assertEqual(selected.sender[0], issuer["floor"])
                self.assertEqual(selected.recipient[0], receiver["floor"])
                self.assertEqual(selected.position, (location_id, 1, 1))
            parcel = lab.attempt(lab.grant.receive, pack, state, lab.offer(pack, issuer, state), "received")
            elsewhere = replace(parcel, player_position=MapPosition(receiver["floor"]-11, 1, 1))
            rows = entries(pack, lab.decode(lab.encode(elsewhere)))
            self.assertTrue(rows[first_selection(rows)].carried)
            self.assertEqual(rows[first_selection(rows)].sender[0], issuer["floor"])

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

    def _visit_by_f6(self, app, inspect=None):
        # Tk delivers a synthetic key to the focused widget. Allow the window
        # manager to map and focus both windows before dispatching each key.
        root = self.root
        finished = tk.BooleanVar(master=root, value=False)
        observed, errors = [], []
        scheduled = set()

        def later(ms, callback):
            def run():
                scheduled.discard(token)
                callback()
            token = root.after(ms, run)
            scheduled.add(token)

        def timeout():
            errors.append("F6 journal did not open and close within the timeout")
            # Break the nested wait_window even if a binding or grab failed.
            try:
                for child in root.winfo_children():
                    if isinstance(child, JournalDialog):
                        child.destroy()
            finally:
                finished.set(True)

        def focused(widget):
            if not widget.winfo_viewable():
                return False
            if root.focus_get() is not widget:
                widget.focus_force()
                return False
            return True

        def close_dialog():
            dialog = root.grab_current()
            if not isinstance(dialog, JournalDialog) or not focused(dialog.table):
                later(25, close_dialog)
                return
            try:
                if inspect is not None:
                    inspect(dialog)
                observed.append((len(dialog.table.get_children()), dialog.title_text.get(),
                                 dialog.detail.get("1.0", "end")))
            finally:
                dialog.table.event_generate("<F6>", when="tail")

        def open_dialog():
            if not focused(app.canvas):
                later(25, open_dialog)
                return
            later(25, close_dialog)
            app.canvas.event_generate("<F6>")
            finished.set(True)

        def callback_error(kind, exc, _traceback):
            errors.append(f"{kind.__name__} {exc}")

        with patch.object(root, "report_callback_exception", callback_error):
            later(5000, timeout)
            later(0, open_dialog)
            try:
                root.wait_variable(finished)
            finally:
                for token in scheduled:
                    root.after_cancel(token)
            root.update()
        self.assertFalse(errors, errors)
        self.assertFalse(app._journal_open)
        self.assertIsNone(root.grab_current())
        self.assertFalse(any(isinstance(w, JournalDialog) for w in root.winfo_children()))
        self.assertEqual(len(observed), 1)
        return observed[0]

    def test_new_save_continue_and_canvas_f6_preserve_progress(self):
        # A synthetic new character carries a source-shaped parcel, without
        # the recipient flag. No NPC is on the fixture map or visible.
        stack = self.facade.coordinator.stack
        seed = stack.create_fresh_start(1)
        seed.player_state = self.state.player_state
        self.pack.draw = lambda *_args: ()
        app = MapWorldDesktop(self.root, self.facade, FixtureViewport(), radius=1,
                              size=(240,160), allow_legacy=False, npc_visuals=self.pack)
        self.root.deiconify()
        self.root.update()
        buttons = {w.cget("text"): w for w in app.save_button.master.winfo_children()
                   if isinstance(w, ttk.Button)}
        with patch.object(stack, "create_fresh_start", return_value=seed):
            buttons["新游戏"].invoke()
        self.assertTrue(app.ready and app.dirty, app.status.get())
        self.assertEqual(str(app.journal_button.cget("state")), "normal")
        self.assertFalse(app.npc_visible_keys)
        self.assertFalse(list(self.folder.iterdir()))
        app.save_button.invoke()
        self.assertFalse(app.dirty, app.status.get())
        original, revision = app.session, app.revision
        self.assertIsNotNone(revision)
        self.assertEqual(revision, self.facade.save_revision(SAVE_KEY))
        before = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        self.assertTrue(before)
        buttons["继续游戏"].invoke()
        self.assertIsNot(app.session, original, app.status.get())
        self.assertEqual(app.session, original)
        self.assertTrue(app.ready and not app.dirty)
        loaded = app.session
        encoded = encode_local_runtime_session(loaded)
        with patch.object(self.facade, "save_game", side_effect=AssertionError) as save:
            count, status, detail = self._visit_by_f6(app)
            save.assert_not_called()
        self.assertEqual((count, status), (12, "未接取"))
        self.assertIn("已携带", detail)
        self.assertIn(location(tuple(self.receiver[k] for k in ("floor", "x", "y"))), detail)
        self.assertIs(app.session, loaded)
        self.assertEqual(encode_local_runtime_session(app.session), encoded)
        self.assertTrue(app.ready and not app.dirty)
        self.assertEqual(app.revision, revision)
        self.assertEqual({p.name: p.read_bytes() for p in self.folder.iterdir()}, before)

    def test_map_status_disambiguates_adjacent_doors_after_walk_and_resume(self):
        from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology
        stack = self.facade.coordinator.stack
        stack.world_adapter.topology = HistoricalWorldTopology(
            maps={2000: HistoricalMapDefinition(2000, 120, 120)}, legacy_warps=())
        seed = stack.create_fresh_start(2)
        seed.player_state = self.state.player_state
        seed.position = MapPosition(2000, 102, 81)
        self.pack.draw = lambda *_args: ()
        app = MapWorldDesktop(self.root, self.facade, FixtureViewport(), radius=1,
                              size=(240,160), allow_legacy=False, npc_visuals=self.pack)
        app.hometown.set("2")
        with patch.object(stack, "create_fresh_start", return_value=seed):
            app.new()
        self.assertTrue(app.ready, app.status.get())
        self.assertNotIn("尚未开放", app.status.get())
        original = app.session
        for key, x, phrase in (("Up", 103, "委托房间 2011"), ("z", 102, "委托入口在（103, 80）")):
            app.move(key)
            self.assertEqual(app.session.player_position, MapPosition(2000, x, 80), app.status.get())
            self.assertIn(phrase, app.status.get())
            app.save()
            self.assertFalse(app.dirty, app.status.get())
            before = self.facade.save_revision(SAVE_KEY)
            app.resume()
            self.assertIn(phrase, app.status.get())
            self.assertEqual(self.facade.save_revision(SAVE_KEY), before)
            dialog = JournalDialog(self.root, entries(self.pack, app.session), dirty=False)
            try:
                dialog.room_button.invoke()
                text = dialog.detail.get("1.0", "end")
                self.assertIn("门外" if x == 103 else "另一间房的门", text)
            finally:
                dialog.destroy()
        app.move("c")
        self.assertNotIn("尚未开放", app.status.get())
        self.assertEqual(app.session, original)

    def test_read_only_guide_switches_and_restores_selection(self):
        from tools.stoneage_quest_exchange_guide import entries as guide_entries
        from tests.test_stoneage_quest_first_counter import combined_pack
        from tools.stoneage_map_world_start import player_state
        from tools.stoneage_quest_exchange_runtime import CONTRACT
        pack = combined_pack()
        # The courier-only sample has its own test contract and must stay out.
        self.assertEqual(guide_entries(pack, self.state), ())
        session = replace(self.state, contract_id=CONTRACT, player_state=player_state(1, initial_stone=99),
                          world_flags=frozenset())
        guide = guide_entries(pack, session)
        self.assertEqual(len(guide), 12)
        before = encode_local_runtime_session(session)
        view = JournalDialog(self.root, entries(pack, session), dirty=True, exchanges=guide)
        try:
            view._buttons["当前相关"].invoke()
            self.assertGreaterEqual(len(view.visible), 2)
            view.table.selection_set("1")
            view.guide_button.invoke()
            self.assertEqual(len(view.table.get_children()), 12)
            self.assertEqual(view.room_button.winfo_manager(), "")
            view.match_button.invoke()
            self.assertEqual(len(view.visible), 4)
            self.assertIn("空背包领票", view.detail.get("1.0", "end"))
            view.query.set("2708")
            self.assertFalse(view.visible)
            self.assertIn("未找到", view.title_text.get())
            view.match_button.invoke()
            text = view.detail.get("1.0", "end")
            self.assertEqual(len(view.visible), 1)
            self.assertEqual(text.count("需原词"), 6)
            self.assertIn("2708", text)
            self.assertNotIn("fixture-a", text)
            self.assertEqual(str(view.detail.cget("state")), "disabled")
            view.query.set("2446")
            self.assertEqual(len(view.visible), 2)
            self.assertIn("×15", view.detail.get("1.0", "end"))
            view.guide_button.invoke()
            self.assertFalse(view.in_guide)
            self.assertEqual(view.table.selection(), ("1",))
            self.assertEqual(view.room_button.winfo_manager(), "pack")
            self.assertEqual(view.last_filter, "当前相关")
            view.room_button.invoke()
            self.assertEqual(view.title_text.get(), "房间入口")
            self.assertEqual(encode_local_runtime_session(session), before)
            self.assertFalse(list(self.folder.iterdir()))
        finally:
            view.destroy()
        self.assertFalse(view.query.trace_info())

    def test_f6_ticket_routes_preserve_selection_filters_and_saved_character(self):
        from tests.test_stoneage_quest_first_counter import combined_pack
        from tools.stoneage_map_world_start import player_state
        pack = combined_pack()
        pack.texts = {}
        pack.draw = lambda *_args: ()
        stack = self.facade.coordinator.stack
        seed = stack.create_fresh_start(1)
        seed.player_state = player_state(1, initial_stone=99)
        app = MapWorldDesktop(self.root, self.facade, FixtureViewport(), radius=1,
                              size=(240, 160), allow_legacy=False, npc_visuals=pack)
        self.root.deiconify()
        self.root.update()
        with patch.object(stack, "create_fresh_start", return_value=seed):
            app.new()
        self.assertTrue(app.ready, app.status.get())
        app.save()
        app.resume()
        state, revision = app.session, app.revision
        before = encode_local_runtime_session(state)
        saved = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        self.assertTrue(saved and revision is not None and app.ready and not app.dirty)

        def inspect(view):
            self.assertFalse(view.route_button.winfo_manager())
            view._buttons["当前相关"].invoke()
            view.table.selection_set("1")
            view.guide_button.invoke()
            view.match_button.invoke()
            self.assertEqual(len(view.visible), 4)
            for home in range(1, 5):
                query = str(home * 1000 + 12)
                view.query.set(query)
                self.assertEqual(len(view.visible), 1)
                self.assertEqual(view.route_button.winfo_manager(), "pack")
                self.assertEqual(view.route_button.cget("text"), "查看路线")
                detail = view.detail.get("1.0", "end")
                self.assertIn("空背包领票", detail)
                view.route_button.invoke()
                self.assertEqual(view.route_button.cget("text"), "返回组合")
                text = view.detail.get("1.0", "end")
                self.assertIn("出发屋", text)
                self.assertEqual("下一站" in text, home <= 2)
                self.assertEqual(text.count("落点"), 6 if home <= 2 else 2)
                self.assertEqual(str(view.detail.cget("state")), "disabled")
                view.route_button.invoke()
                self.assertEqual(view.detail.get("1.0", "end"), detail)
                self.assertEqual((view.table.selection(), view.query.get(), view.only_matches.get()),
                                 (("0",), query, True))
            view.route_button.invoke()
            view.query.set("10605")
            self.assertFalse(view.visible or view.route_view or view.route_button.winfo_manager())
            view.match_button.invoke()
            self.assertEqual(len(view.visible), 2)
            for i, y in enumerate((32, 34)):
                view.table.selection_set(str(i))
                view._show_selected()
                self.assertEqual(view.route_button.winfo_manager(), "pack")
                combo = view.detail.get("1.0", "end")
                view.route_button.invoke()
                text = view.detail.get("1.0", "end")
                self.assertIn("等级条件传送（参考）", text)
                self.assertIn(location((10605, 40, y)), text)
                self.assertNotIn(location((10605, 40, 66-y)), text)
                self.assertEqual(str(view.detail.cget("state")), "disabled")
                view.route_button.invoke()
                self.assertEqual(view.detail.get("1.0", "end"), combo)
                self.assertEqual(view.table.selection(), (str(i),))
            view.query.set("2708")
            self.assertFalse(view.route_button.winfo_manager())
            view.query.set("2012")
            view.route_button.invoke()
            view.guide_button.invoke()
            self.assertEqual((view.last_filter, view.table.selection()), ("当前相关", ("1",)))
            self.assertFalse(view.in_guide or view.route_view or view.route_button.winfo_manager())
            self.assertEqual(view.room_button.winfo_manager(), "pack")

        with patch.object(self.facade, "save_game", side_effect=AssertionError) as save, \
                patch.object(self.facade, "move_one_cell", side_effect=AssertionError) as move, \
                patch.object(pack.quest_exchange_transactions, "open", side_effect=AssertionError) as trade:
            self._visit_by_f6(app, inspect)
            for action in (save, move, trade):
                action.assert_not_called()
        self.assertIs(app.session, state)
        self.assertEqual(encode_local_runtime_session(state), before)
        self.assertTrue(app.ready and not app.dirty)
        self.assertEqual(app.revision, revision)
        self.assertEqual(self.facade.save_revision(SAVE_KEY), revision)
        self.assertEqual({p.name: p.read_bytes() for p in self.folder.iterdir()}, saved)

    def test_herb_routes_return_to_selected_combination_and_hold_the_other_region(self):
        from tests.test_stoneage_quest_first_counter import combined_pack
        from tools.stoneage_quest_exchange_guide import entries as guide_entries
        from tools.stoneage_quest_exchange_runtime import CONTRACT
        pack = combined_pack()
        state = replace(self.state, contract_id=CONTRACT, hometown_ordinal=4)
        before = encode_local_runtime_session(state)
        view = JournalDialog(self.root, entries(pack, state), dirty=True, exchanges=guide_entries(pack, state))
        try:
            view.guide_button.invoke()
            for floor, note in ((3105, "实走 3 步"), (3305, "原地交谈"), (10605, "暂时无法核实")):
                view.query.set(str(floor))
                self.assertEqual(view.route_button.cget("text"), "查看路线")
                selected, combo = view.table.selection(), view.detail.get("1.0", "end")
                view.route_button.invoke()
                self.assertEqual(view.route_button.cget("text"), "返回组合")
                text = view.detail.get("1.0", "end")
                self.assertIn(note, text)
                self.assertNotIn("等级条件传送", text)
                self.assertEqual("第 4 村出发屋" in text, floor != 10605)
                view.route_button.invoke()
                self.assertEqual(view.detail.get("1.0", "end"), combo)
                self.assertEqual((view.table.selection(), view.query.get()), (selected, str(floor)))
                view.route_button.invoke()
            view.guide_button.invoke()
            self.assertFalse(view.in_guide or view.route_view or view.route_button.winfo_manager())
            self.assertEqual(encode_local_runtime_session(state), before)
            self.assertFalse(list(self.folder.iterdir()))
        finally:
            view.destroy()

    def test_ticket_desk_turn_failure_then_retry_issue_and_reload(self):
        from tests.test_stoneage_quest_first_counter import combined_pack
        from tools.stoneage_character_npc_exchange_reference import exchange_tag
        from tools.stoneage_map_world_start import player_state
        from tools.stoneage_quest_exchange_runtime import ticket_issues
        from tools.stoneage_singleplayer_world import HistoricalMapDefinition, HistoricalWorldTopology
        pack = combined_pack()
        pack.texts = {}
        key = ("chatroom/chatroom.create", 0)
        position, plan = ticket_issues()[key]
        stack = self.facade.coordinator.stack
        stack.world_adapter.topology = HistoricalWorldTopology(
            maps={1012: HistoricalMapDefinition(1012, 40, 40)}, legacy_warps=())
        seed = stack.create_fresh_start(1)
        seed.player_state = player_state(1, initial_stone=99)
        seed.position = position

        def draw(canvas, actor, rect, *_args):
            self.assertEqual(actor, position)
            self.assertTrue(rect[0] <= plan.site.x <= rect[2] and rect[1] <= plan.site.y <= rect[3])
            canvas.create_text(110, 45, text="票台", tags=exchange_tag(key))
            return (key,)

        pack.draw = draw
        view = FixtureViewport()
        app = MapWorldDesktop(self.root, self.facade, view, radius=3, size=(320,240),
                              allow_legacy=False, npc_visuals=pack)
        app.hometown.set("1")
        with patch.object(stack, "create_fresh_start", return_value=seed):
            app.new()
        self.assertTrue(app.ready, app.status.get())
        original = app.session
        self.assertTrue(app.canvas.find_withtag(exchange_tag(key)))
        self.assertTrue(app.canvas.tag_bind(exchange_tag(key), "<Button-1>"))
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=True) as ask:
            view.fail = True
            app._open_original_exchange(key)
            self.assertIs(app.session, original)
            self.assertEqual(app.pose_key, "Down")
            self.assertFalse(app.ready)
            ask.assert_not_called()
            view.fail = False
            app._recover()
            self.assertTrue(app.ready, app.status.get())
            app._open_original_exchange(key)
            self.assertEqual(ask.call_count, 2)
            self.assertEqual((app.pose_key, app.session.player_position), ("e", position))
            self.assertIn("已领票", app.status.get())
            self.assertTrue(app.dirty)
            self.assertFalse(original.player_state.inventory)
            self.assertEqual([item.template_id.value for item in app.session.player_state.inventory.values()],
                             [2521])
            app.save()
            self.assertFalse(app.dirty, app.status.get())
            revision = self.facade.save_revision(SAVE_KEY)
            self.assertIsNotNone(revision)
            app.resume()
            app._open_original_exchange(key)
            self.assertIn("已持有本村票", app.status.get())
            self.assertEqual(ask.call_count, 2)
            self.assertEqual(self.facade.save_revision(SAVE_KEY), revision)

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
                self.assertEqual(str(dialog.room_button.cget("state")), "disabled")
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
                dialog.room_button.invoke()
                room_text = dialog.detail.get("1.0", "end")
                self.assertEqual(dialog.title_text.get(), "房间入口")
                self.assertIn("尚未开放时段入室", room_text)
                self.assertIn("701–930", room_text)
                self.assertIn("20 分 13 秒", room_text)
                self.assertIn(location(row.position), room_text)
                self.assertIn(location(door_for(row.recipient).source), room_text)
                self.assertEqual("发件外门" in room_text, row.sender is not None)
                if row.sender is not None:
                    self.assertIn(location(door_for(row.sender).source), room_text)
                self.assertEqual(str(dialog.detail.cget("state")), "disabled")
                dialog.room_button.invoke()
                self.assertEqual(dialog.detail.get("1.0", "end"), text)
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
