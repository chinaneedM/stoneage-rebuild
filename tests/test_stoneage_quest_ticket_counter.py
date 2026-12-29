"""Real source pins, synthetic actors and occupancy, no private resources."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock, patch

from tests import test_stoneage_quest_exchange_runtime as original
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_singleplayer_domain import InventorySlot, MapPosition, PlayerState
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode


class TicketCounter(TestCase):
    @classmethod
    def setUpClass(cls):
        original.RuntimeExchange.setUpClass()
        cls.fixture = original.RuntimeExchange().fixture
        cls.offers = exchange.ticket_issues()

    def setup_desk(self, key, *, empty=True):
        position, plan = self.offers[key]
        target = next(p for p in exchange.catalogue().values() if p.site.key == key and len(p.ids)==1)
        pack, adapter, state, visible = self.fixture(target)
        if empty:
            state = replace(state, player_state=replace(state.player_state, inventory={}))
        state = replace(state, player_position=position)
        args = (pack, key, state, visible)
        return adapter, args, plan

    def test_exact_issue_no_charge_and_no_duplicate(self):
        self.assertEqual(len(self.offers),4)
        for key in self.offers:
            a,args,plan=self.setup_desk(key)
            pack,_,start,v=args
            raw=encode(start)
            self.assertIsNone(a.open(*args))
            q=a.open(*args,counter_facing=(1,0))
            self.assertEqual(q.quote.plan,plan)
            self.assertIn("无需交出",exchange.describe(q))
            _,r=a.respond(*args,q,4,counter_facing=(1,0))
            done,status=a.respond(*args,r,1,counter_facing=(1,0))
            self.assertEqual(status,"settled")
            self.assertEqual(encode(start),raw)
            self.assertEqual(replace(done,player_state=replace(done.player_state,inventory={})),start)
            ticket=done.player_state.inventory[InventorySlot(0)]
            self.assertEqual(ticket.template_id.value,plan.requested[0])
            self.assertIs(ticket.view["quest_exchange_reference_only"],True)
            self.assertIsNone(a.open(pack,key,done,v,counter_facing=(1,0)))
            self.assertIn("已持有",a.unavailable_reason(pack,key,done,v,counter_facing=(1,0)))
            self.assertEqual(a.respond(*args,r,1,counter_facing=(1,0)),(start,"stale"))

    def test_no_global_distance_or_empty_bag_exception(self):
        for p in exchange.catalogue().values():
            if p.keyword:
                continue
            pack,a,s,v=self.fixture(p)
            pos=MapPosition(p.site.floor,p.site.x-2,p.site.y)
            empty=replace(s,player_state=replace(s.player_state,inventory={}))
            self.assertIsNone(a.open(pack,p.site.key,empty,v))
            self.assertIsNone(a.open(pack,p.site.key,empty,v,counter_facing=(1,0)))
            two=replace(s,player_position=pos)
            self.assertIsNone(a.open(pack,p.site.key,two,v))
            result=a.open(pack,p.site.key,two,v,counter_facing=(1,0))
            self.assertEqual(result is not None,p.site.key in self.offers or p.site.key in exchange.mine_counters())
            if result:
                self.assertEqual(result.quote.plan,p)
            self.assertIsNone(a.open(pack,p.site.key,replace(two,player_position=replace(pos,y=pos.y+1)),
                                     v,counter_facing=(1,0)))

    def test_direction_and_live_identity_rechecked_for_each_confirmation(self):
        key=next(iter(self.offers))
        for orientation in ((True,0),(1,0.0),[1,0],(-1,0),(1,1),None):
            a,args,_=self.setup_desk(key)
            self.assertIsNone(a.open(*args,counter_facing=orientation))
            q=a.open(*args,counter_facing=(1,0))
            self.assertEqual(a.respond(*args,q,4,counter_facing=orientation),(args[2],"stale"))
            q=a.open(*args,counter_facing=(1,0))
            _,r=a.respond(*args,q,4,counter_facing=(1,0))
            self.assertEqual(a.respond(*args,r,1,counter_facing=orientation),(args[2],"stale"))
        for change in ("removed","hidden","changed","new_session"):
            a,args,_=self.setup_desk(key)
            pack,_,s,v=args
            q=a.open(*args,counter_facing=(1,0))
            _,r=a.respond(*args,q,4,counter_facing=(1,0))
            if change=="removed":
                pack.registry.remove(pack.live_gate.additions[key].object_id)
            elif change=="hidden":
                v.clear()
            elif change=="changed":
                pack.exchanges[key]["graphic"]+=1
            else:
                s=replace(s)
            self.assertEqual(a.respond(pack,key,s,v,r,1,counter_facing=(1,0)),(s,"stale"))

    def test_empty_scope_respects_existing_actor_boundary(self):
        key=next(iter(self.offers))
        a,(pack,_,s,v),_=self.setup_desk(key)
        for fields in (dict(gold=10_000_000),dict(gold=0),dict(gold=99.0),dict(level=2),
                       dict(level=True),dict(transmigrations=1),dict(dead=True),dict(battle_mode=1)):
            actor=PlayerState({**s.player_state.character.fields,**fields})
            wrong=replace(s,player_state=replace(s.player_state,character=actor))
            self.assertIsNone(a.open(pack,key,wrong,v,counter_facing=(1,0)))
        self.assertIsNone(a.open(pack,key,replace(s,world_flags=frozenset({"other"})),v,counter_facing=(1,0)))
        self.assertIsNone(a.open(pack,key,s,v,counter_facing=(1,0),keyword=""))

    def desk_app(self):
        key=next(iter(self.offers))
        a,(pack,_,s,v),_=self.setup_desk(key)
        app=object.__new__(MapWorldDesktop)
        app.ready,app.dirty=True,False
        app.npc_visuals,app.session,app.npc_visible_keys=pack,s,v
        app.pose_key,app.pose_index="Down",1
        app.root=object()
        app.status,app.canvas,app.summary=Mock(),Mock(),Mock()
        app._position_label=lambda:"desk"
        app.viewport=Mock()
        app.render=Mock(return_value=True)
        return app,key,a

    def test_click_turns_in_place_and_rechecks_visible_after_redraw(self):
        for failure in ("frame","gone","changed","ok"):
            app,key,a=self.desk_app()
            before=app.session
            if failure=="frame":
                app.render.return_value=False
            if failure=="gone":
                app.render.side_effect=lambda *_:app.npc_visible_keys.clear() or True
            if failure=="changed":
                app.render.side_effect=lambda *_:setattr(app,"session",replace(before)) or True
            with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True) as ask:
                app._open_original_exchange(key)
            self.assertEqual(ask.call_count,2 if failure=="ok" else 0)
            self.assertEqual(app.dirty,failure=="ok")
            self.assertEqual(app.session.player_position,before.player_position)
            self.assertEqual(app.pose_key,"Down" if failure=="frame" else "e")
            self.assertIsNone(a._pending)

    def test_cancel_or_turn_during_modal_is_atomic(self):
        for sequence in ([False],[True,False],[True,True]):
            app,key,a=self.desk_app()
            start=app.session
            choices=iter(sequence)
            def modal(*args,**kwargs):
                if sequence==[True,True] and "最终" in args[0]:
                    app.pose_key="Down"
                return next(choices)
            with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=modal) as ask:
                app._open_original_exchange(key)
            self.assertEqual(ask.call_count,len(sequence))
            self.assertIs(app.session,start)
            self.assertFalse(app.dirty)
            self.assertIsNone(a._pending)
