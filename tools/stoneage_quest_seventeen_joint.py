"""Actual event17 request and held gate from the two live chain saves."""
from unittest.mock import patch
from tools import stoneage_quest_seventeen_runtime as event
from tools import stoneage_quest_two_dialog as dialog
from tools import stoneage_quest_chain_journal as routes
from tools import stoneage_quest_chain_journal_live as journal
from tools import stoneage_quest_two_station_walk as shared
from tools import stoneage_quest_station_seven_eight_trial as prior
from tools.stoneage_quest_two_joint import _buttons
from tools.stoneage_singleplayer_domain import MapPosition,InventorySlot

_REAL=dialog.show_seventeen


def drive_window(app,root,prompt,reference,confirm,body,action,click):
    shared.require(root is app.root and prompt.body==body and prompt.action==action
                   and (confirm is None)==(action is None),"different event17 dialog")
    win,text=_REAL(root,prompt,reference=reference,confirm=confirm)
    buttons={w.cget("text"):w for w in _buttons(win)}
    shared.require(str(text.cget("state"))=="disabled" and text.get("1.0","end-1c")==body
                   and set(buttons)==({"关闭","查看原参数"}|({action} if action else set())),
                   "different event17 real widget scope")
    buttons[click].invoke()
    shared.require(not win.winfo_exists(),"event17 window not closed")


def act(app):
    rt=app.npc_visuals.quest_exchange_transactions
    b=rt.seventeen
    state=app.session
    before=shared.encode(state)
    old=[]
    for mode in ("close","decline","accept"):
        seen=[]
        def drive(root,prompt,*,reference,confirm):
            index=len(seen)
            receipt=index==1
            shared.require(app.session is state and not app.dirty if not receipt else
                           app.session is not state and app.dirty and event.stage(b,app.session)=="active",
                           "premature event17 commit")
            seen.append(index)
            if confirm is not None:
                old.append(confirm)
            drive_window(app,root,prompt,reference,confirm,b.people[0].pages[index],
                         None if receipt else "接取","关闭" if receipt or mode=="close" else "接取")
        with patch.object(dialog,"show_seventeen",side_effect=drive), \
                patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=mode=="accept") as ask, \
                patch.object(rt,"open",side_effect=AssertionError("anonymous exchange")), \
                patch.object(app.facade,"save_game",side_effect=AssertionError("unexpected save")):
            app._open_original_exchange(event.KEY)
        shared.require(seen==([0,1] if mode=="accept" else [0]) and ask.call_count==int(mode!="close")
                       and shared.encode(state)==before,"event17 reply sequence")
        if mode!="accept":
            shared.require(app.session is state and not app.dirty,"event17 cancellation changed state")
    result=app.session
    shared.require(result is not state and event.stage(b,result)=="active" and app.dirty
                   and event.base_snapshot(b,result)==state,"event17 missing actual successor")
    with patch.object(dialog,"show_seventeen",side_effect=AssertionError("retired event17 page")), \
            patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=AssertionError("retired prompt")):
        for cb in old:
            cb()
    shared.require(app.session is result and shared.encode(state)==before,"retired event17 changed state")
    return result


def repeat(app):
    rt=app.npc_visuals.quest_exchange_transactions
    b,state=rt.seventeen,app.session
    before=shared.encode(state)
    seen=[]
    def read(root,prompt,*,reference,confirm):
        seen.append(True)
        drive_window(app,root,prompt,reference,confirm,b.people[0].pages[1],None,"关闭")
    with patch.object(dialog,"show_seventeen",side_effect=read), \
            patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=AssertionError("repeated request")):
        app._open_original_exchange(event.KEY)
    shared.require(seen==[True] and app.session is state and shared.encode(state)==before and not app.dirty,
                   "repeated request changed event17")


def held_gate(app):
    state=app.session
    before=shared.encode(state)
    seen=[]
    def read(root,prompt,*,reference,confirm):
        seen.append(True)
        body=event.gate_status(state)
        shared.require("2457、2458、2459" in body and "不执行传送" in body,"material refusal text")
        drive_window(app,root,prompt,reference,confirm,body,None,"关闭")
    reject=AssertionError("held gate reached a transfer handler")
    with patch.object(dialog,"show_seventeen",side_effect=read), \
            patch.object(app,"_paid_return_dialogue",side_effect=reject), \
            patch.object(app,"_level_original_warp",side_effect=reject), \
            patch.object(app,"_multiplier_original_warp",side_effect=reject), \
            patch.object(app,"_wallet117_original_warp",side_effect=reject), \
            patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=reject), \
            patch.object(app.facade,"save_game",side_effect=reject):
        app._open_original_warp(event.GATE)
    shared.require(seen==[True] and app.session is state and shared.encode(state)==before and not app.dirty,
                   "held gate changed event17")


def verify(app,facade,pack,workspace):
    shared._disposable_only(app,facade,workspace)
    b=pack.quest_exchange_transactions.seventeen
    shared.require(type(b) is event.Binding,"event17 binding unavailable")
    parents={h:f"quest-chain-live-{h}-6" for h in (3,4)}
    protected={shared.SAVE_KEY:facade.save_revision(shared.SAVE_KEY),
               **{k:facade.save_revision(k) for k in parents.values()}}
    shared.require(all(protected[k] is not None for k in parents.values()),"missing live chain saves")
    exclusions=tuple(prior.source_walk._avoid(prior.source_walk._geometry()))+(
        event.SITE[:3],event.GATE_POINT,(200,479,507))
    rows=[]
    for home,slot in parents.items():
        state=facade.continue_game(slot)
        origin=shared.encode(state)
        shared.require(event.stage(b,state)=="ready" and state.player_position==MapPosition(20401,14,11),
                       "different live event17 predecessor")
        at,lengths=shared.walk_route(facade,state,routes.FOLLOWUP_REFS[home],event.STAND,exclusions)
        shared._frame(app,pack,at,event.KEY)
        app.pose_key="e"
        journal.verify(app,workspace,7,followup="ready")
        result=act(app)
        save=f"quest-seventeen-live-{home}-request"
        state=shared.readback(facade,save,result)
        rev=facade.save_revision(save)
        app.session,app.dirty=state,False
        repeat(app)
        journal.verify(app,workspace,7,followup="active")
        at,inside=shared.walk_route(facade,state,routes.INSIDE_REFS,event.GATE_STAND,exclusions)
        key=f"quest-seventeen-live-{home}-gate"
        state=shared.readback(facade,key,at)
        shared._frame(app,pack,state,event.GATE,warp=True)
        app.pose_key="e"
        held_gate(app)
        journal.verify(app,workspace,7,followup="active")
        shared.require(event.stage(b,state)=="active" and event.missing_materials(state)==event.MATERIALS
                       and not state.player_state.pets
                       and all(facade.save_revision(k)==v for k,v in protected.items())
                       and facade.save_revision(save)==rev and shared.encode(facade.continue_game(slot))==origin,
                       "event17 changed protected save or material state")
        rows.append(dict(birth=home,approach_steps=sum(lengths),inside_steps=sum(inside),
                         total_steps=sum(lengths)+sum(inside),transactions=1,readbacks=2,
                         cancellations=2,retired_refusals=3,repeated_refusals=1,
                         journal_views=3,gate_readonly=1,
                         items=[state.player_state.inventory[InventorySlot(i)].template_id.value for i in range(5)],
                         active=[6,17],completed=[1,7,8]))
    return dict(rows=rows,actual_modern_ui=True,source_bound_text=True,original_ui=False,
                material_obtained=False,warp_executed=False,battle_run=False,actual_pet_created=False,
                position_substitutions=0,user_save_modified=False)
