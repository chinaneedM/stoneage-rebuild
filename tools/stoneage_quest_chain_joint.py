"""Actual modern chain interaction and walking, Linux disposable acceptance.

Use actual event1 returned saves and the exact original UI text bound at
startup. No trial-state conversion, original callbacks, battle or pet grant.
"""
from unittest.mock import patch

from tools import stoneage_quest_chain_runtime as event
from tools import stoneage_quest_two_dialog as dialog
from tools import stoneage_quest_two_station_walk as shared
from tools import stoneage_quest_one_station_walk as birth
from tools import stoneage_quest_station_seven_eight_trial as previous
from tools.stoneage_quest_two_joint import _buttons
from tools.stoneage_quest_exchange_runtime import revision
from tools.stoneage_singleplayer_domain import InventorySlot,MapPosition

APPROACH={3:(4257,1071,1822),4:(4303,1089,1824)}
OUT={3:(1823,1087),4:(1825,1087)}
BACK={3:(1089,1822),4:(1089,1824)}
STATION_LEGS={2:(),3:(1828,1830,1834),4:(1836,1838),5:(),6:(1839,1837,1835,1831,1829)}
ACTION_STEPS=((("接取",),True),(("同意","领取"),False),
              (("接取",),True),(("同意","领取"),False),
              (("同意","交付"),False),(("接取",),True),(("同意","交付"),False))


def _window(app,root,prompt,ref,confirm,expected,action):
    shared.require(root is app.root and prompt.body==expected and prompt.action==action
                   and callable(ref) and (confirm is None)==(action is None),
                   "different source chain dialog")
    # Invoke real Tk controls through the unpatched function retained below.
    win,text=_REAL_DIALOG(root,prompt,reference=ref,confirm=confirm)
    buttons={w.cget("text"):w for w in _buttons(win)}
    shared.require(str(text.cget("state"))=="disabled" and text.get("1.0","end-1c")==expected
                   and set(buttons)==({"关闭","查看原参数"}|({action} if action else set())),
                   "different chain dialog controls")
    return win,buttons


_REAL_DIALOG=dialog.show_chain


def act(app,index):
    rt=app.npc_visuals.quest_exchange_transactions
    binding=rt.chain
    step=event.STEPS[index]
    state=app.session
    before=shared.encode(state)
    shared.require(event.stage(binding,state)==index and not app.dirty
                   and state.player_position==MapPosition(*step.stand),"different chain predecessor")
    contact=binding.people[step.person]
    key=contact.site.key
    texts=contact.pages[step.ordinal]
    actions,request=ACTION_STEPS[index]
    retired=[]
    # Close opening, decline first choice, close second ACCEPT page, then
    # accept all. No early commit is permitted on an ACCEPT.
    modes=("close","decline","accept") if request else ("close","decline","close_final","accept")
    for mode in modes:
        seen=[]

        def drive(root,prompt,*,reference,confirm):
            page=len(seen)
            receipt=request and mode=="accept" and page==1
            expected=texts[page]
            action=None if receipt else actions[page]
            shared.require((app.session is state and not app.dirty and shared.encode(state)==before)
                           if not receipt else
                           (app.session is not state and app.dirty and event.stage(binding,app.session)==index+1),
                           "premature or missing chain commit")
            win,buttons=_window(app,root,prompt,reference,confirm,expected,action)
            seen.append(action)
            if confirm is not None:
                retired.append(confirm)
            name="关闭" if mode=="close" or mode=="close_final" and page==1 or receipt else action
            buttons[name].invoke()
            shared.require(not win.winfo_exists(),"chain window did not close")

        with patch.object(dialog,"show_chain",side_effect=drive), \
                patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=mode!="decline") as ask, \
                patch.object(rt,"open",side_effect=AssertionError("unexpected anonymous exchange")), \
                patch.object(app.facade,"save_game",side_effect=AssertionError("unexpected direct save")):
            app._open_original_exchange(key)
        wanted=([actions[0]] if mode in ("close","decline") else list(actions)+
                ([None] if request else []))
        shared.require(seen==wanted and ask.call_count==int(mode!="close")
                       and (not ask.called or ask.call_args.kwargs["default"]=="no")
                       and shared.encode(state)==before,"different chain page sequence or confirmation")
        if mode!="accept":
            shared.require(app.session is state and not app.dirty,"cancelled chain changed state")
    result=app.session
    shared.require(result is not state and app.dirty and event.stage(binding,result)==index+1
                   and result.player_position==state.player_position
                   and result.player_state.character==state.player_state.character,
                   "missing live chain successor")
    with patch.object(dialog,"show_chain",side_effect=AssertionError("retired callback reopened a page")), \
            patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=AssertionError("retired callback prompted")):
        # Retired callbacks from earlier pages of the committed transaction
        # must fail. Closed-but-not-yet-invalidated callbacks are superseded
        # by the next opening and the single-use token.
        for call in retired:
            call()
    shared.require(app.session is result and shared.encode(state)==before,"retired callback changed state")
    return result,len(retired),len(modes)-1


def held(app,state):
    rt=app.npc_visuals.quest_exchange_transactions
    binding=rt.chain
    n,ordinal,stand,pose=event.HELD
    contact=binding.people[n]
    shared._frame(app,app.npc_visuals,state,contact.site.key)
    app.pose_key=pose
    before=shared.encode(state)
    seen=[]
    def view(root,prompt,*,reference,confirm):
        win,buttons=_window(app,root,prompt,reference,confirm,contact.pages[ordinal][0],None)
        seen.append(True)
        buttons["关闭"].invoke()
    with patch.object(dialog,"show_chain",side_effect=view), \
            patch("tools.stoneage_map_world_desktop.messagebox.askyesno",side_effect=AssertionError("held pet prompted")), \
            patch.object(rt,"open",side_effect=AssertionError("held pet reached exchange")), \
            patch.object(app.facade,"save_game",side_effect=AssertionError("held pet wrote save")):
        app._open_original_exchange(contact.site.key)
    shared.require(seen==[True] and app.session is state and not app.dirty and shared.encode(state)==before
                   and not state.player_state.pets and event.stage(binding,state)==2,
                   "held pet boundary changed state")


def verify(app,facade,pack,workspace):
    shared._disposable_only(app,facade,workspace)
    rt=pack.quest_exchange_transactions
    binding=rt.chain
    shared.require(type(binding) is event.Binding and binding.one is rt.one
                   and len(facade.coordinator.topology.maps)==1067,
                   "source-bound chain runtime unavailable")
    people=event.stations()
    exclusions=tuple((s.floor,s.x,s.y) for s,*_ in people.values())+((200,479,507),)
    # Preserve all six-map source occupants, as in the already accepted walk.
    exclusions=tuple(set(exclusions)|previous.source_walk._avoid(previous.source_walk._geometry()))
    parent_slots={h:f"quest-one-journey-return-{h}" for h in (3,4)}
    protected={shared.SAVE_KEY:facade.save_revision(shared.SAVE_KEY),
               **{k:facade.save_revision(k) for k in parent_slots.values()}}
    shared.require(all(protected[k] is not None for k in parent_slots.values()),"missing returned event1 save")
    rows=[]
    for home in (3,4):
        state=facade.continue_game(parent_slots[home])
        origin=shared.encode(state)
        shared.require(event.stage(binding,state)==0 and state.player_position==MapPosition(*birth.STARTS[home]),
                       "different event1 saved origin")
        from tools import stoneage_quest_chain_journal_live as journal
        app.session,app.ready,app.dirty=state,True,False
        journal.verify(app,workspace,0)
        receipts=[]
        all_revisions={}
        for index,step in enumerate(event.STEPS):
            travel=0
            if index==2:
                at,lengths=shared.walk_route(facade,state,BACK[home],event.HELD[2],exclusions)
                travel+=sum(lengths)
                held(app,at)
                state=at
            refs=APPROACH[home] if index==0 else OUT[home] if index==1 else STATION_LEGS[index]
            if state.player_position!=MapPosition(*step.stand):
                at,lengths=shared.walk_route(facade,state,refs,step.stand,exclusions)
                travel+=sum(lengths)
            else:
                shared.require(index==5 and not refs,"unverified stationary step")
                at=state
            contact=binding.people[step.person]
            shared._frame(app,pack,at,contact.site.key)
            app.pose_key=step.pose
            result,retired,cancelled=act(app,index)
            save=f"quest-chain-live-{home}-{index}"
            shared._disposable_only(app,facade,workspace)
            state=shared.readback(facade,save,result)
            all_revisions[save]=facade.save_revision(save)
            shared.require(state is not result and event.stage(binding,state)==index+1
                           and shared.encode(result)==shared.encode(state)
                           and all(facade.save_revision(k)==v for k,v in {**protected,**all_revisions}.items()),
                           "chain readback or unrelated save drift")
            app.session,app.dirty=state,False
            journal.verify(app,workspace,index+1)
            receipts.append(dict(step=index,walk_steps=travel,readbacks=1,cancellations=cancelled,
                                 retired_refusals=retired))
        expected=[2427,2414,2414,1206]
        shared.require(event.stage(binding,state)==7 and not state.player_state.pets
                       and [state.player_state.inventory[InventorySlot(i)].template_id.value for i in range(4)]==expected
                       and state.world_flags==event.progress_flags(home,7)
                       and shared.encode(facade.continue_game(parent_slots[home]))==origin,
                       "incorrect final live chain or parent save")
        rows.append(dict(birth=home,rows=receipts,walk_steps=sum(r["walk_steps"] for r in receipts),
                         transactions=7,save_readbacks=7,held_reward_contacts=1,journal_views=8,
                         items=expected,active=[6],completed=[1,7,8]))
    return dict(rows=rows,actual_modern_ui=True,source_bound_text=True,
                original_native_ui=False,actual_pet_created=False,battle_run=False,
                position_substitutions=0,provided_2414=False,user_save_modified=False)
