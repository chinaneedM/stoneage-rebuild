"""Only synthetic text and items. Exercise live identity, decisions, disk and stale windows."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from unittest.mock import Mock,patch
import unittest

from tests.test_stoneage_quest_first_counter import combined_pack
from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tools import stoneage_quest_two_runtime as event
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_singleplayer_domain import InventorySlot,MapPosition,PlayerState


def setup_pack():
    pack=combined_pack()
    gate=pack.live_gate
    registry=gate.registry_provider()
    people={}
    for number,site in event.stations().items():
        key=site.key
        actor=registry.register_character(object_id=f"station-{number}",
            position=MapPosition(site.floor,site.x,site.y),overable=False,provenance="synthetic")
        gate.additions[key]=actor
        row=pack.exchanges[key]=dict(key=key,role="ExChangeMan",indexed=True,
            graphic=site.graphic,floor=site.floor,x=site.x,y=site.y,
            sections=[dict(number=n,branch=b,source_line=i) for n,b,i in event.SECTIONS])
        people[number]=event.Contact(site,event.exchange._row_signature(row,site),actor,
                                    "request_fixture","issued_fixture","accept_fixture","thanks_fixture")
    items={n:dict(name="fixture",image_alias=n,raw_type=16,raw_level=0,source_row_sha256="sample")
           for n in (2414,2415)}
    pack.quest_exchange_transactions.two=event.Binding(MappingProxyType(people),MappingProxyType(items))
    return pack


class TwoChoices(unittest.TestCase):
    def setUp(self):
        pack=self.pack=setup_pack()
        self.rt=pack.quest_exchange_transactions
        self.binding=self.rt.two
        self.reg=pack.live_gate.registry_provider()
        self.facade=FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        self.facade.coordinator.occupancy_registry=self.reg
        app=self.app=object.__new__(MapWorldDesktop)
        app.npc_visuals,app.facade,app.root=pack,self.facade,object()
        app.status,app.canvas,app.summary,app.details=Mock(),Mock(),Mock(),None
        app.pose_index,app.viewport=0,None
        app.render=Mock(return_value=True)
        app._position_label=lambda:"test"
        self.views=self.enterContext(patch("tools.stoneage_quest_two_dialog.show_dialog"))
        self.ask=self.enterContext(patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True))
        self.old=self.enterContext(patch.object(event.reference,"show_exchange"))
        self.at(self.facade.new_game(1),22)

    def at(self,state,number):
        app=self.app
        (floor,x,y),pose=event.STANDS[number]
        self.key=self.binding.people[number].site.key
        app.session=replace(state,player_position=MapPosition(floor,x,y))
        app.ready,app.dirty,app.pose_key=True,False,pose
        app.npc_visible_keys={self.key}
        return app.session

    def choose(self,action):
        self.views.reset_mock()
        self.app._open_original_exchange(self.key)
        self.assertEqual(self.views.call_count,1)
        call=self.views.call_args
        self.assertEqual(call.args[1].action,action)
        self.assertNotIn("fixture",repr(call.args[1]))
        return call.kwargs["confirm"]

    def test_two_directions_each_decline_commit_readback_revisit(self):
        for home,origin in ((1,22),(2,21)):
            for gold in (1_000_000,10_000_000):
                birth=self.facade.new_game(home)
                who=PlayerState({**birth.player_state.character.fields,"gold":gold})
                state=replace(birth,player_state=replace(birth.player_state,character=who))
                for number,action,phase in ((origin,"接取","active"),(43-origin,"交付","completed")):
                    original=self.at(state,number)
                    raw=encode(original)
                    self.ask.return_value=False
                    decline=self.choose(action)
                    decline()
                    self.assertIs(self.app.session,original)
                    self.assertFalse(self.app.dirty)
                    self.ask.return_value=True
                    decline()
                    self.assertIs(self.app.session,original)
                    self.choose(action)()
                    self.assertTrue(self.app.dirty)
                    outcome=self.app.session
                    self.assertEqual(self.views.call_count,2)
                    self.assertIsNone(self.views.call_args.kwargs["confirm"])
                    self.assertEqual(encode(original),raw)
                    self.assertEqual(outcome.world_flags,{f"quest:2:{home}:{phase}"})
                    self.assertEqual(outcome.player_state.character,who)
                    self.assertEqual(outcome.player_state.inventory[InventorySlot(0)].template_id.value,event.ITEM[number])
                    self.assertIsNone(self.choose(None))
                    self.facade.save_game("test",outcome)
                    state=self.facade.continue_game("test")
                    self.assertEqual(event.stage(self.binding,state),phase)
                self.at(state,origin)
                self.views.reset_mock()
                self.app._open_original_exchange(self.key)
                self.views.assert_not_called()
                self.assertFalse(self.app.dirty)

    def test_recheck_equal_session_replacement_and_reference_button(self):
        state=self.app.session
        choose=self.choose("接取")
        inspect=self.views.call_args.kwargs["reference"]
        inspect()
        self.assertEqual(self.old.call_count,1)
        self.app.session=replace(state)
        inspect()
        self.assertEqual(self.old.call_count,1)
        choose()
        self.ask.assert_not_called()
        self.assertFalse(self.app.dirty)

    def test_two_windows_stale_on_newer_open_or_during_second_choice(self):
        state=self.app.session
        obsolete=self.choose("接取")
        now=self.choose("接取")
        obsolete()
        self.ask.assert_not_called()
        self.ask.side_effect=lambda *_a,**_k:self.app.npc_visible_keys.clear() or True
        now()
        self.assertIs(self.app.session,state)
        self.assertFalse(self.app.dirty)
        self.assertFalse(state.world_flags or state.player_state.inventory)

    def test_equal_actor_after_modal_and_duplicate_occupant_refused(self):
        who=self.binding.people[22].actor
        def swap(*a,**kw):
            self.reg.remove(who.object_id)
            self.reg.upsert(replace(who))
            return True
        self.ask.side_effect=swap
        self.choose("接取")()
        self.assertFalse(self.app.dirty)
        self.reg.upsert(replace(who,object_id="duplicate"))
        self.views.reset_mock()
        self.app._open_original_exchange(self.key)
        self.views.assert_not_called()

    def test_turn_failure_and_success_and_away_click(self):
        app=self.app
        app.pose_key="z"
        app.render.return_value=False
        app._open_original_exchange(self.key)
        self.assertEqual(app.pose_key,"z")
        self.views.assert_not_called()
        app.render.return_value=True
        self.choose("接取")
        self.assertEqual(app.pose_key,"e")
        app.session=replace(app.session,player_position=MapPosition(1000,57,123))
        self.views.reset_mock()
        app._open_original_exchange(self.key)
        self.views.assert_not_called()

    def test_wrong_provenance_stacks_other_flags_or_extra_items_preserved(self):
        self.choose("接取")()
        carried=self.app.session
        k=InventorySlot(0)
        item=carried.player_state.inventory[k]
        for view in ({**item.view,"quantity":2},{**item.view,"quest_two_station":21},
                     {**item.view,"quest_two_birth":True},{**item.view,"raw_level":False},
                     {**item.view,"quest_two_station":22.0},{**item.view,"courier_reference_only":True}):
            modified=replace(item,view=view)
            inventory={k:modified}
            bad=replace(carried,player_state=replace(carried.player_state,inventory=inventory))
            self.assertIsNone(event.transition(self.binding,bad,21,"交付"))
            self.assertIs(inventory[k],modified)
        second=InventorySlot(1)
        for bad in (replace(carried,hometown_ordinal=2),replace(carried,world_flags={"quest:2:2:active"}),
                    replace(carried,world_flags=carried.world_flags|{"other"}),
                    replace(carried,player_state=replace(carried.player_state,inventory={})),
                    replace(carried,player_state=replace(carried.player_state,
                                    inventory={k:item,second:replace(item,slot=second)}))):
            self.assertIsNone(event.stage(self.binding,bad))

    def test_unsupported_players_and_directions(self):
        state=self.app.session
        for h in (3,4):
            self.assertIsNone(event.stage(self.binding,replace(state,hometown_ordinal=h)))
        self.assertIsNone(event.prompt(self.binding,state,21))
        for key,value in (("level",True),("level",2),("dead",True),("battle_mode",1),
                          ("transmigrations",1),("gold",99),("gold",10_000_000.0),("gold",9_999_000)):
            character=PlayerState({**state.player_state.character.fields,key:value})
            bad=replace(state,player_state=replace(state.player_state,character=character))
            self.assertIsNone(event.stage(self.binding,bad))

    def test_codec_failure_does_not_publish_new_player(self):
        state=self.app.session
        before=encode(state)
        confirm=self.choose("接取")
        with patch.object(event.exchange,"decode_local_runtime_session",side_effect=ValueError):
            confirm()
        self.assertIs(self.app.session,state)
        self.assertEqual(encode(state),before)
        self.assertFalse(self.app.dirty)

    def test_active_readback_blocks_the_competing_parcel_and_shop_without_poisoning_return(self):
        from tools import stoneage_quest_request_courier_roundtrip as courier
        from tools.stoneage_quest_in_progress import restriction
        references=courier.bind_fixture()
        for home,origin in ((1,22),(2,21)):
            self.at(self.facade.new_game(home),origin)
            self.assertIsNone(restriction(self.app.session))
            self.choose("接取")()
            self.facade.save_game("travelling",self.app.session)
            carried=self.facade.continue_game("travelling")
            issuer,receiver=courier.routes(references)[home-1]
            at=courier.near(carried,issuer)
            before=encode(at)
            offer=courier.offer(references,issuer,at)
            self.assertEqual(offer.status,"pending_handover")
            self.assertIn("信物",courier.grant.describe(references,offer))
            result,status=courier.grant.receive(references,issuer["key"],at,{issuer["key"]},
                                               confirmed=True,expected=offer)
            self.assertIs(result,at)
            self.assertEqual(status,"pending_handover")
            self.assertIsNone(courier.offer(references,receiver,courier.near(carried,receiver)))
            self.app.session=at
            self.app.shop=Mock()
            self.app._buy_shop_item()
            self.app._buy_original_item(("other",0))
            self.app.shop.purchase_at.assert_not_called()
            self.assertIn("信物",self.app.status.set.call_args.args[0])
            self.assertEqual(encode(at),before)
            self.at(carried,43-origin)
            self.choose("交付")()
            self.assertIsNone(restriction(self.app.session))
            done=courier.near(self.app.session,issuer)
            self.assertEqual(courier.offer(references,issuer,done).status,"available")

    def test_conflict_scope_is_local_and_direction_specific(self):
        from tools.stoneage_quest_in_progress import restriction
        self.choose("接取")()
        state=self.app.session
        for other in (replace(state,contract_id="other"),replace(state,world_profile="other"),
                      replace(state,hometown_ordinal=2),replace(state,world_flags={"quest:2:1:completed"}),
                      replace(state,world_flags={"unknown"})):
            self.assertIsNone(restriction(other))

    def test_do_not_enter_paid_exit_floor_during_a_handover(self):
        from types import SimpleNamespace
        self.choose("接取")()
        state=self.app.session
        for origin,arrival in (((31401,93,27),(40,1,9)),((31501,33,2),(40,11,18))):
            outside=self.app.session=replace(state,player_position=MapPosition(*origin))
            self.app.dirty=False
            self.app.render.reset_mock()
            inside=replace(outside,player_position=MapPosition(*arrival))
            result=SimpleNamespace(session=inside,resolution=SimpleNamespace(moved=True,warp_triggered=True))
            with patch.object(self.facade,"move_one_cell",return_value=result,create=True):
                self.app.move("e")
                self.assertIs(self.app.session,outside)
                self.assertFalse(self.app.dirty)
                self.assertEqual((self.app.pose_key,self.app.pose_index),("e",0))
                self.app.render.assert_not_called()
                self.assertIn("信物",self.app.status.set.call_args.args[0])
                result.session=replace(outside,player_position=MapPosition(100,78,614))
                self.app.move("e")
                self.assertIs(self.app.session,result.session)
                self.assertTrue(self.app.dirty)

    def test_active_task_keeps_pet_storage_outside_the_handover(self):
        self.choose("接取")()
        state=self.app.session
        before=encode(state)
        key=("boarding",0)
        self.app.npc_visible_keys={key}
        self.app.npc_visuals=Mock(services={key:dict(key=key)})
        with patch("tools.stoneage_character_npc_text_reference.can_read",return_value=True), \
                patch("tools.stoneage_character_npc_pet_boarding.policy_options") as policies:
            self.app._board_original_pet(key)
            policies.assert_not_called()
        self.assertIs(self.app.session,state)
        self.assertEqual(encode(state),before)
        self.assertIn("信物",self.app.status.set.call_args.args[0])
