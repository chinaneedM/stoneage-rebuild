"""Bounded real-source village NPC route and optional private Tk verification.

No raw map, original text, screenshots or save bytes are printed or uploaded.
"""
from collections import deque
from unittest.mock import patch
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_village_npc_reference import load_village_npc_references

STEPS=((1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))

def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def near_route(facade,arrival,npc):
    """Only canonical one-cell steps; no teleport or replacement of player state."""
    origin=arrival.player_position
    queue=deque([(arrival,())])
    seen={origin}
    topology=facade.coordinator.topology
    expanded=0
    while queue and expanded<160:
        session,path=queue.popleft()
        expanded+=1
        p=session.player_position
        if npc.near(p):
            return session,path,expanded
        for dx,dy in STEPS:
            q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
            if q in seen or max(abs(q.x-origin.x),abs(q.y-origin.y))>8:
                continue
            if not topology.is_valid_position(q):
                continue
            walk=facade.move_one_cell(session,destination=q)
            if not walk.resolution.moved or walk.resolution.warp_triggered:
                continue
            dest=walk.session.player_position
            if dest!=q:
                raise ValueError("ordinary NPC route position drift")
            seen.add(q)
            queue.append((walk.session,path+(q,)))
    raise ValueError("source NPC not reached within bounded village route")

def tk_dialogue(facade,viewport,session,npc,refs,preview,classic_ui):
    """Real private art/Tk and click dispatch, capture modal payload without
    displaying or publishing the original text in automation."""
    import tkinter as tk
    from tools.stoneage_map_world_desktop import MapWorldDesktop
    root=tk.Tk()
    try:
        root.withdraw()
        app=MapWorldDesktop(root,facade,viewport,npc_references=refs,
                            npc_preview=preview,classic_ui=classic_ui)
        app._display(session,app._prepare_frame(session),"NPC 联合验证")
        root.deiconify()
        root.update()
        require(app.ready and app.frame_receipt["exact_runtime_LS2MAP_planes_verified"],
                "private NPC world frame not admitted")
        tag=f"npc_reference_{refs.index(npc)}"
        items=app.canvas.find_withtag(tag)
        art=[i for i in items if "npc_source_art" in app.canvas.gettags(i)]
        labels=[i for i in items if app.canvas.type(i)=="text"]
        require(len(art)==len(labels)==1,"private NPC art or label missing")
        require(app.canvas.itemcget(art[0],"image")==str(app.npc_photo),
                "private NPC pixel reference mismatch")
        box=app.canvas.bbox(labels[0])
        require(box is not None,"NPC click target unavailable")
        x,y=(box[0]+box[2])//2,(box[1]+box[3])//2
        require(0<=x<app.size[0] and 0<=y<app.size[1],"NPC click outside canvas")
        with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as dialog:
            app.canvas.event_generate("<Motion>",x=x,y=y)
            root.update()
            app.canvas.event_generate("<Button-1>",x=x,y=y)
            root.update()
            require(dialog.call_count==1 and dialog.call_args.args[1]==npc.dialogue,
                    "actual Tk click did not deliver source dialogue")
        require(app.session==session and not app.dirty,
                "read-only Tk interaction mutated session")
        return True
    finally:
        root.destroy()

def verify_village_npcs(facade,reopened,arrival,npc_dir,*,viewport=None,
                        npc_preview=None,classic_ui=None):
    """Use actual admitted arrival session and both source-qualified records."""
    require(arrival.player_position.floor_id==1000,"NPC smoke wrong village")
    refs=load_village_npc_references(npc_dir)
    require(len(refs)==2,"NPC source count")
    rows=[]
    for npc in refs:
        require(facade.reference_present(npc.object_id,npc.position),
                "source NPC absent from canonical registry")
        near,path,expanded=near_route(facade,arrival,npc)
        require(npc.visible(near.player_position,
                    (near.player_position.x-8,near.player_position.y-8,
                     near.player_position.x+8,near.player_position.y+8)),
                "NPC not in interaction viewport")
        walk=facade.move_one_cell(near,destination=npc.position)
        require(npc.object_id in walk.live_occupancy_object_ids,
                "actual walk failed to consult source NPC occupancy")
        if not walk.static_collision.allowed:
            require(not walk.resolution.moved,"NPC bypassed static collision")
        else:
            require(walk.dynamic_collision.allowed and walk.resolution.moved
                    and walk.session.player_position==npc.position,
                    "overable NPC blocked or changed destination")
        key=f"npc-reference-smoke-{npc.position.x}-{npc.position.y}"
        facade.save_game(key,near)
        revision=facade.save_revision(key)
        actual_tk=False
        if npc_preview is not None:
            require(viewport is not None,"private NPC Tk requires map pixels")
            actual_tk=tk_dialogue(facade,viewport,near,npc,refs,npc_preview,classic_ui)
        require(facade.save_revision(key)==revision,"read-only dialogue changed disk save")
        restored=reopened.continue_game(key)
        require(restored==near and reopened.reference_present(npc.object_id,npc.position)
                and reopened.save_revision(key)==revision,
                "NPC source/save restart mismatch")
        rows.append(dict(cell=[npc.position.x,npc.position.y],
                         approach=[near.player_position.x,near.player_position.y],
                         route=[[q.x,q.y] for q in path],expanded=expanded,
                         static_allowed=walk.static_collision.allowed,
                         dynamic_allowed=walk.dynamic_collision.allowed,
                         occupancy_consulted=True,save_reopened=True,
                         actual_private_tk_click=actual_tk))
    return rows
