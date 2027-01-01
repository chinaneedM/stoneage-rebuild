"""Public directed gates, synthetic bound actors, disposable saves and a real F6 window."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_one_runtime import setup_pack
from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tests.test_stoneage_quest_two_runtime import setup_pack as two_pack
from tools import stoneage_quest_one_journal as journal
from tools import stoneage_quest_one_runtime as event
from tools import stoneage_quest_one_station_walk as trial
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import MapWorldDesktop, SAVE_KEY
from tools.stoneage_quest_courier_approach import geometry, geometry_rows
from tools.stoneage_quest_courier_journal import entries
from tools.stoneage_quest_exchange_guide import entries as exchanges
from tools.stoneage_quest_journal_desktop import JournalDialog, location, one_lines
from tools.stoneage_quest_one_items import marked
from tools.stoneage_singleplayer_domain import InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PlayerState


def snapshots(pack, facade, home):
    """Assemble the four persisted states without executing a conversation."""
    items = pack.quest_exchange_transactions.one.items
    start = replace(facade.new_game(home), player_position=MapPosition(*trial.STARTS[home]))
    active = replace(start, player_position=MapPosition(*event.STANDS[1][0]),
                     world_flags=frozenset({f"quest:1:{home}:active"}))

    def held(number, template):
        slot = InventorySlot(0)
        item = InventoryItem(slot, ItemTemplateId(template), marked(items, home, number))
        return replace(active, player_position=MapPosition(*event.STANDS[number][0]),
                       player_state=replace(active.player_state, inventory={slot: item}))

    done = replace(held(1, 2427), world_flags=frozenset({f"quest:1:{home}:completed"}))
    return start, active, held(2, 2401), done


def display(row):
    return "\n".join(line for line, _ in one_lines(row))


class Progress(unittest.TestCase):
    def setUp(self):
        self.pack = setup_pack()
        self.facade = FixtureFacade(Path(self.enterContext(TemporaryDirectory())))

    def test_all_six_directions_and_exact_stands_match_measured_walk(self):
        physical = {r["placement"]: r for r in geometry_rows(geometry())}
        checked = set()
        for home in (3, 4):
            start = snapshots(self.pack, self.facade, home)[0]
            state = replace(start, player_position=MapPosition(200, 1, 2))
            row = journal.entry(self.pack, state)
            text = display(row)
            self.assertIn(location((200, 1, 2)), text)
            nodes = (home, 1, 2, 1, home)
            points = {home: trial.STARTS[home], **{k: v[0] for k, v in event.STANDS.items()}}
            for leg, src, dst in zip(row.route, nodes[:-1], nodes[1:], strict=True):
                checked.add((src, dst))
                edges = [physical[n] for n in trial.ROUTES[src, dst]]
                self.assertTrue(all(not e["timed"] for e in edges))
                self.assertEqual(leg.gates, tuple((e["source"], e["target"]) for e in edges))
                self.assertEqual((leg.start, leg.end), (points[src], points[dst]))
                self.assertEqual(leg.speaker, event.SPEAKERS.get(dst))
                expected = [leg.start, *(p for edge in leg.gates for p in edge), leg.end]
                if leg.speaker:
                    expected.append(leg.speaker)
                    self.assertEqual(event.STANDS[dst][1], "e")
                for p in expected:
                    self.assertIn(location(p), text)
                    text = text.split(location(p), 1)[1]
            self.assertIn("面向东侧人物", display(row))
            self.assertNotIn("石币", display(row))
        self.assertEqual(checked, set(trial.ROUTES))

    def test_reloaded_next_leg_has_no_source_text_or_runtime_side_effects(self):
        for home in (3, 4):
            for i, state in enumerate(snapshots(self.pack, self.facade, home)):
                self.facade.save_game("route", state)
                loaded = self.facade.continue_game("route")
                previous = encode(loaded)
                revision = self.facade.save_revision("route")
                with patch.object(event, "stations", side_effect=AssertionError), \
                        patch.object(event, "visit", side_effect=AssertionError), \
                        patch.object(self.facade, "save_game", side_effect=AssertionError), \
                        patch.object(Path, "read_bytes", side_effect=AssertionError):
                    row = journal.entry(self.pack, loaded)
                    text = display(row)
                    if i in (1, 2):
                        from tools.stoneage_quest_in_progress import _guidance
                        message = _guidance(self.pack, loaded)
                        self.assertIn(row.status, message)
                        self.assertIn(row.route[0].title, message)
                        if i == 2:
                            self.assertNotIn("取件", message)
                self.assertEqual(row.status, ("可接取", "待取件", "待交付", "已完成")[i])
                self.assertEqual(tuple(leg.title for leg in row.route), ("接取", "取件", "交付", "回家")[i:])
                self.assertIn(("空包", "领取", "交付", "2427")[i], text)
                self.assertIn("同号物品不能替代", text)
                self.assertIn("1000 万", text)
                for token in ("fixture-", "box-", "quest:1:", "quest_one_", "source_row_sha256"):
                    self.assertNotIn(token, text + repr(row))
                self.assertEqual(encode(loaded), previous)
                self.assertEqual(self.facade.save_revision("route"), revision)
                self.assertEqual(self.facade.store.load(SAVE_KEY), "preserved")

    def test_ineligible_snapshots_have_no_route_and_ambiguous_sources_have_no_page(self):
        start, active, carrying, done = snapshots(self.pack, self.facade, 3)
        slot = InventorySlot(0)
        item = carrying.player_state.inventory[slot]
        other = replace(item, view={**item.view, "quest_one_birth": 4})
        fields = start.player_state.character.fields
        for bad in (replace(start, player_state=replace(start.player_state,
                            character=PlayerState({**fields, "gold": 1_000_000}))),
                    replace(start, player_state=replace(start.player_state,
                            character=PlayerState({**fields, "level": 2}))),
                    replace(active, world_flags=active.world_flags | {"other"}),
                    replace(carrying, player_state=replace(carrying.player_state, inventory={slot: other})),
                    replace(done, world_flags=active.world_flags)):
            row = journal.entry(self.pack, bad)
            self.assertEqual((row.status, row.route), ("条件不齐", ()))
            self.assertNotIn("入口", display(row))
        for bad in (self.facade.new_game(2), replace(start, contract_id="other")):
            self.assertIsNone(journal.entry(self.pack, bad))
        rt = self.pack.quest_exchange_transactions
        with patch.object(rt, "one", None):
            self.assertIsNone(journal.entry(self.pack, start))
        for person in rt.one.people.values():
            with patch.dict(self.pack.exchanges[person.site.key], graphic=float(person.site.graphic)):
                self.assertIsNone(journal.entry(self.pack, start))
        reg = self.pack.live_gate.registry_provider()
        reg.upsert(replace(rt.one.people[2].actor, object_id="duplicate"))
        self.assertIsNone(journal.entry(self.pack, start))

    def test_f6_chooses_only_the_current_hometowns_task(self):
        with patch("tests.test_stoneage_quest_one_runtime.combined_pack", return_value=two_pack()):
            pack = setup_pack()
        app = object.__new__(MapWorldDesktop)
        app.facade, app.npc_visuals = self.facade, pack
        app.journal_button, app.canvas, app.root = object(), Mock(), Mock()
        app.root.grab_current.return_value = None
        app._journal_open, app.ready, app.dirty = False, True, True
        with patch("tools.stoneage_quest_journal_desktop.JournalDialog") as dialog:
            for home in (1, 3, 2, 4):
                state = app.session = self.facade.new_game(home)
                before = encode(state)
                self.assertEqual(app.show_journal(), "break")
                opts = dialog.call_args.kwargs
                self.assertEqual((opts["one"] is not None, opts["two"] is not None), (home > 2, home < 3))
                self.assertEqual((len(dialog.call_args.args[1]), len(opts["exchanges"])), (12, 12))
                self.assertTrue(app.dirty)
                self.assertFalse(app._journal_open)
                self.assertIs(app.session, state)
                self.assertEqual(encode(state), before)


class JournalTk(unittest.TestCase):
    def test_read_only_page_preserves_the_exchange_filter_and_selection(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.geometry("360x220+24+24")
        root.update()
        pack = setup_pack()
        facade = FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        state = snapshots(pack, facade, 4)[2]
        before = encode(state)
        win = JournalDialog(root, entries(pack, state), dirty=True, exchanges=exchanges(pack, state),
                            one=journal.entry(pack, state))
        win.deiconify()
        win.guide_button.invoke()
        win.query.set("4012")
        root.update()
        previous = win.table.selection(), win.title(), win.detail.get("1.0", "end")
        self.assertIsNone(win.two_button)
        self.assertIn("待交付", win.one_button.cget("text"))
        win.one_button.invoke()
        root.update()
        self.assertTrue(win.in_one)
        self.assertFalse(win.in_two)
        self.assertEqual(str(win.one_detail.cget("state")), "disabled")
        self.assertIn("尚未存档", win.summary_label.cget("text"))
        self.assertIn(location((20105, 25, 33)), win.one_detail.get("1.0", "end"))
        self.assertIn(location((4006, 14, 20)), win.one_detail.get("1.0", "end"))
        win.one_button.invoke()
        root.update()
        self.assertFalse(win.in_one)
        self.assertTrue(win.in_guide)
        self.assertEqual(win.query.get(), "4012")
        self.assertEqual((win.table.selection(), win.title(), win.detail.get("1.0", "end")), previous)
        self.assertEqual(encode(state), before)
        self.assertEqual(facade.store.load(SAVE_KEY), "preserved")
