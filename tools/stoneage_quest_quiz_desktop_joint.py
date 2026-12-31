"""Actual Tk controls on the disposable qualified map stack.

No production binding. The joint app has no pixel viewport; final render
sink verifies the real facade viewport instead of claiming map pixel replay.
"""
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from tools import stoneage_quest_quiz_desktop as ui
from tools import stoneage_quest_quiz_world_transaction as world
from tools import stoneage_quest_quiz_local_transaction as tx
from tools import stoneage_quest_quiz_local_model as model
from tools import stoneage_quest_quiz_full_round as full
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_local_runtime_core import encode_local_runtime_session
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_map_world_desktop import SAVE_KEY


WORLD_ARCHIVE="STONEAGE-QUEST-QUIZ-WORLD-TRANSACTIONS-20261231.json"
WORLD_BLOB="14a7fa644001a073a59e48f24871d5e0980761eb"


def accepted_world():
    r=world.bindings.n._load(WORLD_ARCHIVE,WORLD_BLOB)
    o=r["observation"]
    c=r["compact_owner_inputs"]
    require(r["workflow_conclusion"]=="success" and o["verified"] and c["verified"]
            and o["qualified_sites"]==22 and o["held_sites"]==0
            and o["rounds_settled"]==len(o["rows"])==o["temporary_save_readbacks"]==44
            and o["answers"]==398 and o["reward_credits"]==4 and o["position_changes"]==36
            and all(x["status"]=="settled" and x["readback"] for x in o["rows"])
            and c["configurations"]==22 and c["loaded_rows"]==149 and c["items"]==4
            and c["compact_blob"]==ui.owner.R1_BLOB and c["manifest_bytes"]==22108
            and not any(o[k] for k in ("production_handler_enabled","natural_route_verified",
                "natural_ticket_obtained","player_save_modified","registry_modified",
                "map_modified","question_text_exported"))
            and not any(c[k] for k in ("production_handler_enabled","actual_install",
                "raw_published","save_modified")),"different accepted world receipt")
    return r


DESKTOP_ARCHIVE="STONEAGE-QUEST-QUIZ-DESKTOP-DIALOGS-20261231.json"
DESKTOP_BLOB="cff9872b0e1cf822e62c357fea230072ae339da6"


def accepted_desktop():
    r=world.bindings.n._load(DESKTOP_ARCHIVE,DESKTOP_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="success" and o["verified"] and o["actual_tk_widgets"]
            and o["dialogs"]==len(o["rows"])==6 and o["answers"]==6 and o["temporary_save_readbacks"]==5
            and not any(o[k] for k in ("pixel_viewport_rendered","production_handler_enabled",
                "natural_route_verified","natural_ticket_obtained","player_save_modified","question_text_exported")),
            "different accepted desktop receipt")
    return o


def verify(app,facade,pack,workspace,root,live,world_receipt):
    from tools import stoneage_quest_exchange_joint_smoke as existing
    existing._disposable_only(app,facade,workspace)
    require(world_receipt==accepted_world()["observation"],"different world transaction replay")
    require(world_receipt["verified"] and world_receipt["rounds_settled"]==44
            and world_receipt["answers"]==398 and live==world.accepted_live(),
            "unqualified world transaction predecessor")
    root=Path(root);base=tx.private_controller(root)
    sources=world.bindings.source_sites(root);start_text=ui.starts(root/"data/npc")
    accepted=full.accepted_first()["rows"]
    contacts={r["floor"]:r for r in live["contacts"]}
    registry=dict(facade.coordinator.occupancy_registry.objects)
    before_save=facade.save_revision(SAVE_KEY)
    initial_app=(app.session,app.ready,app.dirty,app.npc_visible_keys)
    require(getattr(pack,"quest_quiz_desktop",None) is None,"quiz already bound")
    rows=[]
    def trial(floor,kind,mode,original=None):
        baseline=next(r for r in accepted if r["floor"]==floor and r["answer_type"]==kind)
        if original is None:
            eligible=base._book.rules[floor].eligible
            draws=[eligible.index(baseline["index"])+1,*baseline["extra_selector_draws"]]
            if baseline["shuffle"] is not None:draws.extend(baseline["shuffle"]["draws"])
        else:draws=model._inputs(original,baseline)
        values=iter(draws)
        from tools import stoneage_quest_quiz_portable as portable
        b=portable.bind(facade,pack,root/"setup.cf",root/"data/npc",root/"data/itemset.txt",
                        root/"data/question.txt",source=lambda:next(values))
        a=b.controller
        require(a._base._book._questions==base._book._questions
                and dict(a._base._book.rules)==dict(base._book.rules)
                and dict(b.starts)==dict(start_text),"different compact desktop binding")
        key=sources[floor]["key"];stand=world.MapPosition(*contacts[floor]["qualified_stands"][0])
        start=replace(tx._fixture(base,floor,0),player_position=stand)
        prior=encode_local_runtime_session(start)
        visible=world._visible(facade,pack,start,app.size)
        app.session,app.ready,app.dirty,app.npc_visible_keys=start,True,False,visible
        require(key in visible,"fixture contact not visible")
        rendered=[]
        def sink(notice):
            current=app.session
            region=facade.read_viewport(current,radius=1)
            require(region.request.floor_id==current.player_position.floor_id,"different final viewport")
            rendered.append(current);return True
        try:
            app._open_original_service(key);d=b.dialog
            require(d is not None and d.phase=="admission" and d.window.grab_current() is d.window
                    and d.body.get("1.0","end-1c")==start_text[floor] and set(d.actions)=={"confirm","cancel"},
                    "different start dialog")
            d.actions["cancel"].invoke()
            require(b.dialog is None and a.save_allowed() and app.session is start and not app.dirty,
                    "declined confirmation changed state")
            app._open_original_service(key);d=b.dialog
            require(d is not None,"admission missing after cancellation")
            with (patch.object(facade,"save_game",side_effect=AssertionError("save while dialog")),
                  patch.object(facade,"move_one_cell",side_effect=AssertionError("move while dialog")),
                  patch.object(facade,"continue_game",side_effect=AssertionError("load while dialog"))):
                app.save();app.move("e");app.resume()
            require(app.session is start and encode_local_runtime_session(start)==prior,
                    "modal guard changed session")
            d.actions["confirm"].invoke();admitted=app.session
            require(admitted is not start and app.dirty and d.phase=="question"
                    and a._base._round.shown.kind==kind and not a.save_allowed()
                    and tx.InventorySlot(0) not in admitted.player_state.inventory,"different button admission")
            count=0;kinds=[]
            while d.phase=="question":
                state=a._base._round;view=d.token.view
                require(d.body.get("1.0","end-1c")==view.text and str(d.body.cget("state"))=="disabled",
                        "different visible private question")
                kinds.append(view.kind)
                if mode=="cancel":
                    d.actions["cancel"].invoke()
                    require(b.dialog is None and a.save_allowed() and app.session is admitted
                            and tx.InventorySlot(0) not in admitted.player_state.inventory,"cancel invented refund")
                    rows.append(dict(floor=floor,kind=kind,mode=mode,answers=0,status="cancelled",readback=False))
                    return
                correct=mode!="missed" if original is None else original["steps"][count]["correct"]
                if view.kind==4:
                    require(set(d.actions)=={"submit","cancel"} and d.input is not None,"different text controls")
                    right=base._book._questions[state.shown.index][1][1]
                    wrong=b"!" if right!=b"!" else b"?"
                    require(right not in wrong,"unqualified wrong text")
                    d.input.insert(0,(right if correct else wrong).decode("cp950","strict"))
                    d.actions["submit"].invoke()
                else:
                    require(set(d.actions)==set(range(1,len(view.options)+1))|{"cancel"}
                            and [d.actions[i].cget("text") for i in range(1,len(view.options)+1)]
                            ==[f"{i}. {s}" for i,s in enumerate(view.options,1)],"different visible option order")
                    selection=state.shown.displayed if correct else (1 if state.shown.displayed!=1 else 2)
                    d.actions[selection].invoke()
                count+=1
                require(count<=base._book.rules[floor].count,"answer dialog did not advance")
            require(d.phase=="completion" and count==base._book.rules[floor].count
                    and next(values,None) is None and not a.save_allowed()
                    and d.body.get("1.0","end-1c")==d.token.message,"different completion dialog")
            completion=d.token
            require(completion.score==(original["score"] if original else int(mode!="missed")),"different UI score")
            d.dismiss()
            require(b.dialog is d and not a.save_allowed(),"completed result discarded")
            with patch.object(app,"render",side_effect=sink):d.actions["settle"].invoke()
            updated=app.session
            require(len(rendered)==1 and rendered[0] is updated and b.dialog is None
                    and a.save_allowed() and app.dirty and encode_local_runtime_session(start)==prior
                    and updated.player_position==(stand if completion.warp is None else world.MapPosition(*completion.warp)),
                    "different dialog settlement")
            restored=readback(facade,f"quiz-tk-{len(rows)}",updated)
            require(restored==updated and facade.save_revision(SAVE_KEY)==before_save,"temporary save changed predecessor")
            rows.append(dict(floor=floor,kind=kind,mode=mode,answers=count,
                             kinds=kinds,status="settled",readback=True))
        finally:
            if b.dialog is not None:b.dialog._retire()
            del pack.quest_quiz_desktop
    try:
        for kind in (1,2,4):trial(800,kind,"met")
        trial(800,2,"missed")
        trial(800,4,"cancel")
        original=next(r for r in model.accepted_full()["rows"] if r["floor"]==801 and r["mode"]=="threshold_met")
        trial(801,original["first_kind"],"multiple",original)
        require(len(rows)==6 and sum(r["answers"] for r in rows)==6
                and sum(r["readback"] for r in rows)==5 and {r["kind"] for r in rows}=={1,2,4}
                and registry==dict(facade.coordinator.occupancy_registry.objects)
                and before_save==facade.save_revision(SAVE_KEY),"different Tk coverage")
    finally:app.session,app.ready,app.dirty,app.npc_visible_keys=initial_app
    receipt=dict(verified=True,rows=rows,dialogs=6,answers=6,temporary_save_readbacks=5,
                actual_tk_widgets=True,pixel_viewport_rendered=False,production_handler_enabled=False,
                natural_route_verified=False,natural_ticket_obtained=False,player_save_modified=False,
                question_text_exported=False)
    require(receipt==accepted_desktop(),"different Tk controls via compact startup binding")
    return receipt
