"""Event 2 interaction checks. Require real owner content, no private text in reports."""
from dataclasses import replace
import json
from unittest.mock import patch
from tools import stoneage_quest_two_runtime as event
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_quest_courier_approach import require
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState


def _buttons(widget):
    for child in widget.winfo_children():
        if child.winfo_class()=="TButton":
            yield child
        yield from _buttons(child)


def interact(app,pack,state,number,action):
    """Use the desktop action and original text. Answer only the final confirmation."""
    from tools.stoneage_quest_two_dialog import show_dialog
    rt=pack.quest_exchange_transactions
    key=rt.two.people[number].site.key
    contact=rt.two.people[number]
    original=encode(state)
    require(app.npc_visuals is pack and app.session is state and app.ready and not app.dirty
            and key in app.npc_visible_keys and action in ("接取","交付"),"different event 2 start")
    for accept in (False,True):
        shown=[]
        def inspect(root,prompt,*,reference,confirm):
            first=not shown
            expected=((contact.request if first else contact.issued) if action=="接取" else
                      (contact.accept if first else contact.thanks))
            require(root is app.root and prompt.body==expected and prompt.action==(action if first else None)
                    and callable(reference) and (confirm is not None)==first,"different event 2 dialogue")
            win,text=show_dialog(root,prompt,reference=reference,confirm=confirm)
            buttons={w.cget("text"):w for w in _buttons(win)}
            require(str(text.cget("state"))=="disabled" and text.get("1.0","end-1c")==expected
                    and set(buttons)==({"关闭","查看原参数",action} if first else {"关闭","查看原参数"}),
                    "wrong event 2 text or actions")
            shown.append(prompt.action)
            buttons[action if first else "关闭"].invoke()
            require(not win.winfo_exists(),"event 2 window not closed")
        with patch("tools.stoneage_quest_two_dialog.show_dialog",side_effect=inspect), \
                patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=accept) as ask, \
                patch("tools.stoneage_character_npc_exchange_reference.show_exchange") as previous, \
                patch.object(rt,"open",side_effect=AssertionError("unexpected anonymous exchange")), \
                patch.object(app.facade,"save_game",side_effect=AssertionError("unexpected direct write")):
            app._open_original_exchange(key)
        require(ask.call_count==1 and ask.call_args.kwargs["default"]=="no" and not previous.called
                and shown==([action,None] if accept else [action]) and encode(state)==original,
                "event 2 confirmation or original state drift")
        if not accept:
            require(app.session is state and not app.dirty,"decline changed event 2")
    require(app.session is not state and app.dirty,"event 2 did not commit")
    return app.session


def verify(app,facade,pack,workspace):
    """Position fixtures, two balances, two directions. Independent of the Linux walk."""
    from tools import stoneage_quest_exchange_joint_smoke as joint
    from tools import stoneage_quest_two_journal_live as journal
    joint._disposable_only(app,facade,workspace)
    revision=facade.save_revision(SAVE_KEY)
    binding=pack.quest_exchange_transactions.two
    require(binding and set(binding.people)=={21,22},"both event 2 stations required")
    count=0
    visits=[]
    for gold in (1_000_000,10_000_000):
        for home,origin in ((1,22),(2,21)):
            birth=state=facade.new_game(home)
            require(birth.player_state.character.fields["gold"]==10_000_000,"different source balance")
            before=encode(birth)
            if gold==1_000_000:
                actor=PlayerState({**birth.player_state.character.fields,"gold":gold})
                state=replace(birth,player_state=replace(birth.player_state,character=actor))
            for number,action,phase in ((origin,"接取","active"),(43-origin,"交付","completed")):
                spot,pose=event.STANDS[number]
                contact=binding.people[number]
                at=replace(state,player_position=MapPosition(*spot))
                app.session,app.ready,app.dirty,app.pose_key=at,True,False,pose
                joint._show_site(app,pack,contact.site.key,contact.actor.position)
                if gold==10_000_000 and action=="接取":
                    visits.append(journal.check(app,home,"available",workspace=workspace))
                result=interact(app,pack,at,number,action)
                saved=readback(facade,f"two-position-{home}-{gold}-{number}",result)
                require(event.stage(binding,saved)==phase and saved.player_state.character.fields["gold"]==gold
                        and encode(birth)==before and saved.player_position==at.player_position,
                        "different event 2 position fixture result")
                # Repeat at the same position, including a real disk readback.
                app.session,app.dirty=saved,False
                if gold==10_000_000:
                    visits.append(journal.check(app,home,phase,workspace=workspace))
                with patch("tools.stoneage_quest_two_dialog.show_dialog") as review, \
                        patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as ask:
                    app._open_original_exchange(contact.site.key)
                    require(review.call_count==1 and review.call_args.args[1].action is None
                            and review.call_args.kwargs["confirm"] is None and not ask.called
                            and app.session is saved and not app.dirty,"duplicate event 2 offer")
                state=saved
                count+=1
    require(count==8 and facade.save_revision(SAVE_KEY)==revision,"event 2 fixture coverage")
    print(json.dumps({"two_journal_views":journal.summary(visits)}, sort_keys=True))
    return dict(contacts=count,declines=count,save_reloads=count,repeat_refusals=count,walked_routes=0,
                directions=2,draft_balance_trials=2,configured_balance_trials=2,wallet_changes=0)
