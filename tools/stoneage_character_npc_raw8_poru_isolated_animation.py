"""One source-qualified raw8 animation on its actual map coordinate.

Replay the accepted material and read-only map gates, then temporarily add
only poru/poru02.create:9. Exercise the real NPC pack draw and animation
advance, remove the source, and restore the original registry and pack.
"""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from dataclasses import replace
from tools.stoneage_character_npc_raw8_fallback_complete_visual import prepare
from tools.stoneage_character_npc_raw8_fallback_position_gate import audit as gate_audit
from tools.stoneage_character_npc_unified_reference import facade_from_stack,bind,attach,load_functions,stack_run,apply_expansion_admissions,NpcVisualPack
from tools.stoneage_character_npc_visual_layer import require,pixel
from tools.stoneage_character_npc_text_reference import load_texts
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_character_npc_animation import frame_index

KEY=("poru/poru02.create",9)
CELL=(5533,38,41)

def choose(report):
    require(report["baseline_objects"]==4312 and report["registry_unchanged"] and report["dispositions"]=={"ISOLATED_ANIMATED_REFERENCE_CANDIDATE":1,"OTHER_OR_UNRESOLVED_SPAWN_GATE":2},"exact accepted gate")
    rows=[r for r in report["rows"] if tuple(r["key"])==KEY]
    require(len(rows)==1,"exact source")
    r=rows[0]
    require(r["cell"]==list(CELL) and r["graphic"]==100406 and r["raw_direction"]==8 and r["role"]=="ExChangeMan" and r["disposition"]=="ISOLATED_ANIMATED_REFERENCE_CANDIDATE","exact candidate")
    require(r["seed_evidence"]["placement_id"]==3771 and r["seed_evidence"]["spawn_integrity_issues"]==["NON_OCTANT_RAW_DIRECTION"] and not r["seed_evidence"]["seed_present"],"native seed remains quarantined")
    return r

def draw_at(stack,pack,a,materials,key,cell,graphic,role,provenance):
    import tkinter as tk
    prior,sources,pngs,meta=materials
    group,=[g for g in prior["rows"] if g["graphic"]==graphic]
    frames=[]
    for row in group["frames"]:
        bitmap=row["bitmap"];x,y=meta[bitmap]["offset"];dx,dy=row["frame_offset"]
        frames.append(dict(index=row["adrn_indices"][0],composed_offset=[x+dx,y+dy]))
    p=MapPosition(*cell);v=dict(key=key,floor=p.floor_id,x=p.x,y=p.y,graphic=graphic,direction=8,selected_direction=0,role=role,kind="SPR_NUMERIC_ACTION_0",index=frames[0]["index"],offset=frames[0]["composed_offset"],duration_raw=group["duration_raw"],frames=frames)
    with TemporaryDirectory(prefix="stoneage-raw8-map-fixture-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=a.npc,saves=Path(tmp)))
        bind(pack,a.npc,a.server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(a.npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        load_functions(facade,pack,a.npc,a.setup,a.itemset,a.activity,enemy_data=a.data)
        facade.new_game(1);reg=facade.coordinator.occupancy_registry
        baseline=dict(reg.objects);gate=pack.live_gate;old_add=dict(gate.additions)
        require(len(baseline)==4312 and key not in gate.additions and key not in gate.seeds and all(key not in getattr(pack,k,{}) for k in ("texts","shops","warps","exchanges","services","enemies")),"no existing entity or interaction")
        reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
        status,obj=qualification(v,facade.coordinator.topology,reg,stack.collision_router,reserved,stack.npc_initial_occupancy.overability_profile)
        require(status=="QUALIFIED_TEMPORARY_ADDITION" and obj is not None and obj.object_id not in baseline,"exact isolated qualified object")
        obj=replace(obj,provenance=provenance)
        old_images=pack.images;old_extra=getattr(pack,"private_extra_images",{})
        new_images=dict(old_images);extra=dict(old_extra)
        for row in group["frames"]:
            k=row["bitmap"];idx=row["adrn_indices"][0];m=meta[k]
            im=pixel(pngs[k],m)
            if str(idx) in old_images:require(pack.image(idx).tobytes()==im.tobytes(),"existing image unchanged")
            else:new_images[str(idx)]=m;extra[idx]=im
        root=tk.Tk();root.withdraw();canvas=tk.Canvas(root,width=960,height=640)
        rect=(p.x,p.y,p.x,p.y);size=(960,640)
        count=0
        try:
            pack.images=new_images;pack.private_extra_images=extra
            reg.upsert(obj);gate.additions[key]=obj;pack.by_floor[p.floor_id].append(v)
            require(reg.query(p).objects==(obj,) and pack.draw(canvas,p,rect,size)==[key],"actual source-gated map animation")
            item,=canvas.find_withtag("npc_original_animation_preview")
            require(set(canvas.gettags(item))=={"npc_original_visual_reference","npc_original_animation_preview"},"noninteractive original appearance")
            for i,fr in enumerate(frames):
                elapsed=(i*v["duration_raw"]+25)//26
                require(frame_index(v["duration_raw"],26,elapsed)==i and pack.advance_animation(canvas,elapsed)==[],"actual ordered frame")
                x,y=fr["composed_offset"]
                require(canvas.coords(item)==[480+x,320+y] and canvas.itemcget(item,"image")==str(pack.animation_photos[fr["index"]]),"actual original frame position")
                count+=1
            pack.advance_animation(canvas,v["duration_raw"])
            require(canvas.itemcget(item,"image")==str(pack.animation_photos[frames[0]["index"]]),"actual cycle wrap")
            reg.remove(obj.object_id)
            require(pack.advance_animation(canvas,0)==[key] and not canvas.find_all() and not pack.source_present(key),"actual removal stops animation")
            require(not pack.draw(canvas,p,rect,size),"absent source rejects redraw")
        finally:
            reg.remove(obj.object_id);gate.additions.pop(key,None);pack.by_floor[p.floor_id].remove(v)
            pack.images=old_images;pack.private_extra_images=old_extra;root.destroy()
        require(reg.objects==baseline and gate.additions==old_add and count==26,"exact baseline restoration")
    return count

def audit(stack,pack,a,materials):
    import tkinter as tk
    prior,sources,pngs,meta=materials
    # The gate audit binds and expands its pack. Use a separate pristine pack
    # so the subsequent fixture never binds an already-expanded manifest.
    gate_pack=NpcVisualPack(a.pack)
    try:r=choose(gate_audit(stack,gate_pack,a))
    finally:gate_pack.close()
    count=draw_at(stack,pack,a,materials,KEY,CELL,100406,r["role"],"RECOVERED25_RAW8_SA2903_FALLBACK_REFERENCE_NATIVE_SEED_QUARANTINED")
    return dict(schema="stoneage.character-npc.raw8-poru-isolated-animation.r1",cell=list(CELL),key=list(KEY),
                actual_map_animation_frames=count,actual_preview_wraps=1,actual_removal_checks=2,raw_direction=8,selected_direction=0,
                baseline_objects=4312,original_quarantine_retained=True,new_runtime_admissions=0,new_interactions=0,
                native_final_direction_verified=False,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data","real","palette","spr-index","spr"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();materials=prepare(a.client.parent,a.npc,a.adrn,a.real,a.palette,a.spr_index,a.spr);pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,inspect_stack=lambda s:audit(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a,materials))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
