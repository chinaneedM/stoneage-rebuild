"""All words here are synthetic. Only public numbers and digests are shared."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_first_counter import combined_pack
from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tools import stoneage_quest_mine_messages as notes
from tools import stoneage_quest_mine_message_evidence as evidence
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState


def example():
    pack = combined_pack()
    gate = pack.live_gate
    reg = gate.registry_provider()
    data = {}
    for src in notes.SOURCES:
        key = src.key
        f,x,y = src.site
        site = notes.Site(key,"example","example",f,x,y,src.graphic)
        gate.additions[key] = reg.register_character(object_id=f"fixture-{x}",position=MapPosition(f,x,y),
                                                     overable=False,provenance="fixture")
        row = dict(key=key,role="ExChangeMan",indexed=True,floor=f,x=x,y=y,graphic=site.graphic,
                   sections=[dict(number=src.ordinal+1,branch="MESSAGE",source_line=src.line)])
        pack.exchanges[key] = row
        data[key] = notes.Bound(site,notes.exchange._row_signature(row,site),gate.additions[key],
                                notes.Note(src.title,src.site,"private example"))
    pack.quest_exchange_transactions.mine_notes = MappingProxyType(data)
    return pack,reg


class SourceData(unittest.TestCase):
    def test_pins_match_public_record_and_whole_scope(self):
        rows = evidence.audit()["rows"]
        for src,row in zip(notes.SOURCES,rows,strict=True):
            self.assertEqual((src.key,src.site,src.graphic,src.script,src.line,src.ordinal,src.opening,
                              src.span,src.raw_sha,src.section_sha,notes.CREATE_PIN[1]),
                             (tuple(row["key"]),tuple(row["site"]),row["graphic"],row["script"],
                              row["source_line"],row["ordinal"],row["opening"],tuple(row["byte_range"]),
                              row["raw_sha256"],row["section_sha256"],row["create_sha256"]))

    def test_only_one_five_line_text_field_and_strict_private_bytes(self):
        def read(payload, *, edit=False):
            raw=("EventNo:-1\nTYPE:MESSAGE\nEVENT:LV>0\n"+payload+"\nEventEnd\n").encode("cp950")
            src=replace(notes.SOURCES[0],line=2,span=(0,len(raw)),raw_sha=sha256(raw).hexdigest(),
                        section_sha=sha256(raw.decode("cp950").encode()).hexdigest())
            return notes.decode_note(raw if not edit else raw[:-1]+b"!",src)
        text = read(r"NomalWindowMsg:第一行\n\n第二行")
        self.assertEqual(text.text,"第一行\n\n第二行")
        self.assertNotIn("第一行",repr(text))
        with self.assertRaises(ValueError):
            read("NomalWindowMsg:test",edit=True)
        for payload in ("NomalWindowMsg:","NomalWindowMsg:x\nGetItem:1","Wrong:test",r"NomalWindowMsg:x\t"):
            with self.assertRaises(ValueError):
                read(payload)


class Reader(unittest.TestCase):
    def setUp(self):
        self.pack,self.reg = example()
        self.rt = self.pack.quest_exchange_transactions
        self.visible = {notes.DESK,notes.WORKER}
        facade = FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        facade.coordinator.occupancy_registry = self.reg
        self.at = replace(facade.new_game(1),player_position=MapPosition(1212,15,15))
        self.near = replace(self.at,player_position=MapPosition(1212,11,5))
        app = self.app = object.__new__(MapWorldDesktop)
        app.facade,app.root,app.canvas = facade,object(),Mock()
        app.npc_visuals,app.session,app.npc_visible_keys = self.pack,self.at,self.visible
        app.pose_key,app.pose_index,app.ready,app.dirty = "e",0,True,False
        app.status = Mock()
        app._position_label = lambda:"test"
        app._pose = lambda k,i:setattr(app,"pose_key",k)
        app.render = Mock(return_value=True)

    def lookup(self,state,key=notes.DESK,facing="e"):
        return notes.lookup(self.pack,key,state,self.visible,self.reg,facing)

    def test_exact_desk_and_ordinary_neighbor_do_not_open_a_quote(self):
        with patch.object(self.rt,"open",side_effect=AssertionError), \
                patch.object(self.app.facade,"save_game",side_effect=AssertionError), \
                patch("tools.stoneage_quest_mine_message_desktop.show_note") as display:
            for state,key in ((self.at,notes.DESK),(self.near,notes.WORKER)):
                original=encode(state)
                self.app.session=state
                self.app._open_original_exchange(key)
                self.assertIs(display.call_args.args[1],self.rt.mine_notes[key].note)
                self.assertIs(self.app.session,state)
                self.assertFalse(self.app.dirty)
                self.assertEqual(encode(state),original)
            self.assertEqual(display.call_count,2)
            reference=display.call_args.kwargs["reference"]
            with patch("tools.stoneage_character_npc_exchange_reference.show_exchange") as show:
                reference()
                self.assertEqual(show.call_count,1)
                self.app.session=replace(self.near)
                reference()
                self.assertEqual(show.call_count,1)

    def test_wrong_contract_actor_inventory_flags_or_position_do_not_show(self):
        state = self.at
        self.assertIsNone(self.lookup(state,facing="w"))
        for pos in ((1212,14,15),(1212,15,14),(1212,15,16),(1012,15,15),(1212,16,15)):
            self.assertIsNone(self.lookup(replace(state,player_position=MapPosition(*pos))))
        self.assertIsNone(self.lookup(replace(state,contract_id="courier")))
        self.assertIsNone(self.lookup(replace(state,world_flags=frozenset({"other"}))))
        self.assertIsNone(self.lookup(replace(self.near,player_position=MapPosition(1212,11,6)),notes.WORKER))
        player=state.player_state
        for field,value in (("level",True),("level",2),("transmigrations",1),("battle_mode",1),("dead",True)):
            changed=PlayerState({**player.character.fields,field:value})
            self.assertIsNone(self.lookup(replace(state,player_state=replace(player,character=changed))))
        for n in range(2469,2475):
            player=replace(state.player_state,inventory={0:n})
            self.assertIsNone(self.lookup(replace(state,player_state=player)))

    def test_missing_or_changed_live_binding_and_duplicate_refused(self):
        self.assertIsNotNone(self.lookup(self.at))
        self.visible.remove(notes.DESK)
        self.assertIsNone(self.lookup(self.at))
        self.visible.add(notes.DESK)
        with patch.dict(self.pack.exchanges[notes.DESK],{"graphic":1}):
            self.assertIsNone(self.lookup(self.at))
        with patch.object(self.pack.live_gate,"registry_provider",return_value=None):
            self.assertIsNone(self.lookup(self.at))
        obj = self.pack.live_gate.additions[notes.DESK]
        self.reg.upsert(replace(obj,object_id="fixture-other"))
        self.assertIsNone(self.lookup(self.at))
        self.reg.remove("fixture-other")
        self.reg.remove(obj.object_id)
        self.assertIsNone(self.lookup(self.at))

    def test_desk_turn_requires_new_frame_same_session_and_visible_person(self):
        app=self.app
        app.pose_key="w"
        app.render.return_value=False
        with patch("tools.stoneage_quest_mine_message_desktop.show_note") as display:
            app._open_original_exchange(notes.DESK)
            self.assertEqual(app.pose_key,"w")
            display.assert_not_called()
            app.render.return_value=True
            app.render.side_effect=lambda *_:self.visible.clear() or True
            app._open_original_exchange(notes.DESK)
            display.assert_not_called()
            self.visible.add(notes.DESK)
            app.pose_key="w"
            app.render.side_effect=None
            app._open_original_exchange(notes.DESK)
            self.assertEqual(app.pose_key,"e")
            self.assertEqual(display.call_count,1)

    def test_numeric_lookalikes_do_not_authorize_a_read(self):
        row = self.pack.exchanges[notes.WORKER]
        for obj,k,v in ((row,"graphic",16066.0),(row,"floor",1212.0),(row,"key",(notes.CREATE,5.0)),
                        (row["sections"][0],"number",True),(row["sections"][0],"source_line",9.0)):
            with self.subTest(key=k), patch.dict(obj,{k:v}):
                self.assertIsNone(self.lookup(self.near,notes.WORKER))
        self.assertIsNone(self.lookup(self.near,(notes.CREATE,5.0)))

    def test_adjacent_inspector_still_works_with_gear_or_at_the_inner_desk(self):
        with patch("tools.stoneage_quest_mine_message_desktop.show_note") as display, \
                patch("tools.stoneage_character_npc_exchange_reference.show_exchange") as reference:
            for key,at in ((notes.WORKER,self.near),
                           (notes.DESK,replace(self.at,player_position=MapPosition(1212,17,16)))):
                self.app.session=replace(at,player_state=replace(at.player_state,inventory={0:2469}))
                self.app._open_original_exchange(key)
                reference.assert_called_once_with(self.app.root,self.pack.exchanges[key])
                reference.reset_mock()
            self.app.session=at
            self.app._open_original_exchange(notes.DESK)
            self.assertEqual(reference.call_count,1)
            display.assert_not_called()

    def test_equal_actor_replacement_during_turn_or_before_reference_is_stale(self):
        app=self.app
        app.pose_key="w"
        def swap(key):
            obj=self.pack.live_gate.additions[key]
            self.reg.remove(obj.object_id)
            self.reg.upsert(replace(obj))
            return True
        app.render.side_effect=lambda *_:swap(notes.DESK)
        with patch("tools.stoneage_quest_mine_message_desktop.show_note") as display, \
                patch("tools.stoneage_character_npc_exchange_reference.show_exchange") as previous:
            app._open_original_exchange(notes.DESK)
            display.assert_not_called()
            app.session=self.near
            app._open_original_exchange(notes.WORKER)
            swap(notes.WORKER)
            display.call_args.kwargs["reference"]()
            previous.assert_not_called()
