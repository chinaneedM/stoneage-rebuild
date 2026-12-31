"""Private frozen quiz acceptance without importing historical probe receipts.

Use the compact production binder, existing 1067 world and real Tk controls.
All participants, tickets and locations are explicit fixtures; save files live
only in a temporary directory. Pixel verification requires the actual complete
owner map assets. Never replace absent MAP09 data with another floor's image.
"""
import argparse
import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys

from tools import stoneage_quest_quiz_portable as portable
from tools import stoneage_quest_quiz_local_transaction as tx
from tools import stoneage_quest_quiz_world_transaction as world
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_local_runtime_core import encode_local_runtime_session
from tools.stoneage_map_world_start import run_expansion_stack,facade_from_stack

MODES=("threshold_met","threshold_missed")
FIRST_KIND={"threshold_met":4,"threshold_missed":2}


def controls(book,floor,mode):
    r=book.rules[floor]
    require(mode in MODES,"different controlled mode")
    start=next(i for i in r.eligible if book._questions[i][0][3]==FIRST_KIND[mode])
    indices=(start,*[i for i in r.eligible if i!=start][:r.count-1])
    kinds=tuple(book._questions[i][0][3] for i in indices)
    draws=[]
    for i,kind in zip(indices,kinds,strict=True):
        draws.append(r.eligible.index(i)+1)
        if kind==1:draws.append(1)
        elif kind==2:draws.extend((2,1,1))
        else:require(kind==4,"different question kind")
    return indices,kinds,draws,r.border[0][0]-int(mode=="threshold_missed")


def verify_frames(facade,viewport,live,fixture):
    """Verify every approved stand and configured landing on real map sources."""
    positions=[p for c in live["contacts"] for p in c["qualified_stands"]]
    positions.extend(r["position"] for r in live["landings"])
    require(len(positions)==61,"different viewport scope")
    frames=[]
    for point in positions:
        state=replace(fixture,player_position=world.MapPosition(*point))
        region=facade.read_viewport(state,radius=8)
        image,receipt=viewport.frame(region,state.player_position,size=(960,640))
        require(image.size==(960,640) and region.request.floor_id==point[0]
                and bool(receipt),"different actual map viewport")
        frames.append(list(point))
    return frames


def verify(app,facade,pack,setup,npc,itemset,question,*,pixels=False):
    from tools.stoneage_character_npc_service_reference import service_tag
    from tools.stoneage_quest_first_counter_walk import readback
    from tools.stoneage_map_world_desktop import SAVE_KEY
    live=world.accepted_live()
    values=iter(())
    def draw():return next(values)
    b=portable.bind(facade,pack,setup,npc,itemset,question,source=draw)
    a=b.controller;book=a._base._book
    contacts={r["floor"]:r for r in live["contacts"]}
    facade.new_game(1)
    registry=dict(facade.coordinator.occupancy_registry.objects)
    original_save=facade.save_revision(SAVE_KEY)
    require(original_save is None,"private acceptance save directory not empty")
    rows=[]
    frames=verify_frames(facade,app.viewport,live,tx._fixture(a._base,800,0)) if pixels else []
    def show(state,key):
        app.session,app.ready,app.dirty=state,True,False
        if pixels:
            require(app.render("私人画面验收") and app.photo is not None
                    and len(app.canvas.find_withtag(service_tag(key)))==1,
                    "actual map/NPC frame not available")
            app.root.update_idletasks()
        else:
            app.npc_visible_keys=world._visible(facade,pack,state,app.size)
        require(key in app.npc_visible_keys,"source not visible in fixture")
    def sink(notice):
        p=app.session.player_position
        require(facade.read_viewport(app.session,radius=1).request.floor_id==p.floor_id,
                "different private terminal viewport")
        return True
    if not pixels:app.render=sink
    try:
        for floor in sorted(book.rules):
            for mode in MODES:
                indices,kinds,inputs,target=controls(book,floor,mode)
                values=iter(inputs)
                stand=world.MapPosition(*contacts[floor]["qualified_stands"][0])
                key=a._sources[floor]["key"]
                start=replace(tx._fixture(a._base,floor,0 if mode==MODES[0] else 14),
                              player_position=stand)
                prior=encode_local_runtime_session(start)
                show(start,key)
                app._open_original_service(key)
                d=b.dialog
                require(d is not None and d.phase=="admission"
                        and d.body.get("1.0","end-1c")==b.starts[floor]
                        and d.window.grab_current() is d.window,"different frozen admission")
                if not rows:
                    d.actions["cancel"].invoke()
                    require(b.dialog is None and a.save_allowed() and app.session is start,
                            "declined admission changed state")
                    app._open_original_service(key);d=b.dialog
                    require(d is not None,"missing second admission")
                slot=d.token.slot
                d.actions["confirm"].invoke()
                admitted=app.session
                require(d.phase=="question" and admitted is not start
                        and tx.InventorySlot(slot) not in admitted.player_state.inventory
                        and not a.save_allowed() and encode_local_runtime_session(start)==prior,
                        "different frozen ticket debit")
                for pos,(index,kind) in enumerate(zip(indices,kinds,strict=True),1):
                    state=a._base._round
                    view=d.token.view
                    require(d.phase=="question" and state.shown.index==index
                            and state.shown.kind==kind and view.number==pos
                            and state.history==indices[:pos]
                            and d.body.get("1.0","end-1c")==view.text
                            and str(d.body.cget("state"))=="disabled","different frozen question")
                    correct=pos<=target
                    if kind==4:
                        require(set(d.actions)=={"submit","cancel"} and d.input is not None,
                                "different frozen text controls")
                        right=book._questions[index][1][1]
                        wrong=b"!" if right!=b"!" else b"?"
                        require(right and right not in wrong,"unqualified wrong control")
                        d.input.insert(0,(right if correct else wrong).decode("cp950","strict"))
                        d.actions["submit"].invoke()
                    else:
                        require(set(d.actions)==set(range(1,len(view.options)+1))|{"cancel"}
                                and [d.actions[i].cget("text") for i in range(1,len(view.options)+1)]
                                ==[f"{i}. {s}" for i,s in enumerate(view.options,1)],
                                "different frozen choices")
                        i=state.shown.displayed if correct else (1 if state.shown.displayed!=1 else 2)
                        d.actions[i].invoke()
                    require(a._base._round.score==min(pos,target),"different frozen accumulated score")
                require(d.phase=="completion" and d.token.score==target and next(values,None) is None
                        and d.body.get("1.0","end-1c")==d.token.message,
                        "different frozen completion")
                token=d.token;d.dismiss()
                require(b.dialog is d and not a.save_allowed(),"completed result discarded")
                d.actions["settle"].invoke()
                updated=app.session
                target_position=stand if token.warp is None else world.MapPosition(*token.warp)
                wanted={tx.InventorySlot(7):start.player_state.inventory[tx.InventorySlot(7)]}
                if token.reward is not None:
                    k=tx.InventorySlot(token.credit_slot)
                    wanted[k]=tx.InventoryItem(k,tx.ItemTemplateId(token.reward),
                                               dict(a._base._views[token.reward],**{tx.TAG:True}))
                require(b.dialog is None and a.save_allowed() and updated.player_position==target_position
                        and updated.player_state.inventory==wanted and app.dirty
                        and encode_local_runtime_session(start)==prior
                        and dict(facade.coordinator.occupancy_registry.objects)==registry,
                        "different frozen atomic settlement")
                if pixels:require(app.ready and app.photo is not None,"actual settlement frame failed")
                reopened=readback(facade,f"private-quiz-{len(rows)}",updated)
                require(reopened==updated and facade.save_revision(SAVE_KEY)==original_save
                        and dict(facade.coordinator.occupancy_registry.objects)==registry,
                        "different frozen disk readback")
                rows.append(dict(floor=floor,mode=mode,answers=len(indices),
                    score=target,history_sha256=digest(list(indices)),source=world.bindings.xyz(stand),
                    destination=world.bindings.xyz(target_position),credited=token.reward is not None,
                    moved=token.warp is not None,readback=True,status="settled",kinds=list(kinds)))
        # Active cancellation must not refund the admitted ticket or save a round.
        indices,kinds,inputs,_=controls(book,800,MODES[0]);values=iter(inputs)
        stand=world.MapPosition(*contacts[800]["qualified_stands"][0]);key=a._sources[800]["key"]
        start=replace(tx._fixture(a._base,800,0),player_position=stand)
        show(start,key);app._open_original_service(key);d=b.dialog
        require(d is not None,"missing cancellation fixture")
        d.actions["confirm"].invoke();admitted=app.session
        require(d.phase=="question" and not a.save_allowed(),"missing active cancellation")
        d.actions["cancel"].invoke()
        require(b.dialog is None and a.save_allowed() and app.session is admitted
                and tx.InventorySlot(0) not in admitted.player_state.inventory,
                "active cancellation invented refund")
        require(len(rows)==44 and sum(r["answers"] for r in rows)==398
                and sum(r["credited"] for r in rows)==4 and sum(r["moved"] for r in rows)==36
                and {k for r in rows for k in r["kinds"]}=={1,2,4}
                and facade.save_revision(SAVE_KEY) is None,"different frozen coverage")
        return dict(verified=True,rows=rows,rounds=44,answers=398,reward_credits=4,
                    position_changes=36,temporary_save_readbacks=44,
                    actual_tk_widgets=True,decline_verified=True,active_cancel_verified=True,
                    pixel_viewport_rendered=pixels,verified_pixel_positions=frames,
                    position_fixture=True,natural_ticket_obtained=False,natural_route_verified=False,
                    player_save_modified=False,raw_published=False,question_text_exported=False)
    finally:
        if b.dialog is not None:b.dialog._retire()
        del pack.quest_quiz_desktop


def run(a,*,viewport=None):
    import tkinter as tk
    from tools.stoneage_character_npc_visual_layer import NpcVisualPack
    from tools.stoneage_character_npc_live_visual import bind as bind_live
    from tools.stoneage_character_npc_fixed_live import attach
    from tools.stoneage_character_npc_unified_reference import load_functions
    from tools.stoneage_character_npc_text_reference import load_texts
    from tools.stoneage_map_world_desktop import MapWorldDesktop
    with TemporaryDirectory(prefix="stoneage-quiz-private-saves-") as folder:
        a.saves=Path(folder)
        pack=NpcVisualPack(a.pack)
        def inspect(stack):
            facade=facade_from_stack(stack,a)
            bind_live(pack,a.npc_dir,a.server_map_root,lambda:facade.coordinator.occupancy_registry)
            pack.texts,_=load_texts(a.npc_dir,pack.rows,expanded=True,boards=True)
            attach(facade,pack)
            load_functions(facade,pack,a.npc_dir,a.setup,a.itemset,a.activity,enemy_data=a.data)
            root=tk.Tk()
            if viewport is None:root.withdraw()
            try:
                app=MapWorldDesktop(root,facade,viewport,npc_visuals=pack,allow_legacy=False)
                return verify(app,facade,pack,a.setup,a.npc_dir,a.itemset,a.question,
                              pixels=viewport is not None)
            finally:
                root.destroy()
        try:return run_expansion_stack(a,inspect)["runtime_viewport"]
        finally:pack.close()


def owner_run(bundle):
    """Owner-local real viewport; no installation, migration or user save access."""
    from tools.stoneage_map_world_bundle import resolve_bundle
    from tools.stoneage_map_world_expansion_owner_layout import resolve_expansion_bundle
    from tools.stoneage_map_world_portable_npc import extension_paths
    from tools.stoneage_map_world_combined_expansion_assets import ExpansionAssetBridge
    from tools.stoneage_map_world_viewport import SourceMapViewport
    root=Path(bundle).resolve(strict=True)
    paths=resolve_bundle(root);exp=resolve_expansion_bundle(root);ext=extension_paths(root)
    q=portable.owner.owner_paths(root)
    a=SimpleNamespace(**paths,**exp,pack=ext["npc_visual_pack"],
                      activity=ext["npc_shop_catalogue"],itemset=q["itemset"],
                      data=ext["npc_enemy_data"],question=q["question"])
    with ExpansionAssetBridge(a.expansion_first,a.expansion_residual,a.client_dat_dir,a.server_map_root) as bridge:
        v=SourceMapViewport(expansion=bridge,map09=a.map09,actor_preview=a.actor_preview,
            village_exit=a.village_exit_preview,village1000=a.village1000_preview,
            village3000=a.village3000_preview,village_all=a.village_all_preview,
            server_map_root=a.server_map_root,world_gap=a.world_gap_preview,client_dat_dir=a.client_dat_dir)
        try:return run(a,viewport=v)
        finally:v.close()


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--owner-bundle",type=Path)
    for name in ("expansion-carrier","client-dat-dir","npc-dir","server-map-root",
                 "setup","mapset","client-adrn","pack","activity","itemset","data","question"):
        p.add_argument("--"+name,type=Path)
    p.add_argument("--viewport-real",type=Path)
    p.add_argument("--viewport-palette",type=Path)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args(argv)
    manual=("expansion_carrier","client_dat_dir","npc_dir","server_map_root",
            "setup","mapset","client_adrn","pack","activity","itemset","data","question")
    require(not a.receipt.exists(),"receipt must be a new file")
    exact_pixels=(a.viewport_real is not None or a.viewport_palette is not None)
    require(not exact_pixels or (a.viewport_real is not None and a.viewport_palette is not None),
            "both exact viewport inputs required")
    if a.owner_bundle is not None:
        require(not exact_pixels and all(getattr(a,k) is None for k in manual),"mixed owner and manual inputs")
        result=owner_run(a.owner_bundle)
        install=None
    else:
        require(sys.platform=="win32" and getattr(sys,"frozen",False)
                and all(getattr(a,k) is not None for k in manual),
                "explicit frozen private Windows check required")
        install=portable.private_install_check(a.expansion_carrier,a.npc_dir,a.setup,a.itemset)
        if exact_pixels:
            from tools.stoneage_quest_quiz_viewport_probe import QuizViewport
            viewport=QuizViewport(a.client_dat_dir,a.server_map_root,a.client_adrn,
                                  a.viewport_real,a.viewport_palette)
            try:
                result=run(a,viewport=viewport)
                result["pixel_proof"]=viewport.proof()
            finally:viewport.close()
        else:result=run(a)
    result.update(frozen=bool(getattr(sys,"frozen",False)),private_install=install)
    with a.receipt.open("x",encoding="utf-8") as stream:json.dump(result,stream,sort_keys=True)


if __name__=="__main__":main()
