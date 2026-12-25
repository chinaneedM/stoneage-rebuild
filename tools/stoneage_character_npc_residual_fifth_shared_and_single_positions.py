"""Recover exact residual pair 16026/6 and audit two blocked single positions.

Reuse private original material, never invent a source, change coordinates,
relax collision, select a functional branch, or create a live NPC.
"""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from dataclasses import replace
from tools.stoneage_character_npc_residual_position_reconciliation import audit as position_audit
from tools.stoneage_character_npc_unified_reference import facade_from_stack,bind,attach,load_functions,stack_run,apply_expansion_admissions,NpcVisualPack
from tools.stoneage_character_npc_visual_layer import require
from tools.stoneage_character_npc_text_reference import load_texts
from tools.stoneage_character_npc_graphic_qualification import decode_pairs
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_overlap_shared_visual import exact_occupants
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_world_census import PINS,read
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP

CELL=(11107,44,37)
KEYS=(("genout/shop_event.create",10),("genout/shop_event.create",13))
SINGLES=((("genout/1000npc_m.create",24),(1000,93,66)),(("genout/2000npc_m.create",14),(2000,73,69)))

def select(report):
    require(report["unique_target_cells"]==19 and report["baseline_objects"]==4312 and report["registry_unchanged"],"accepted position gate")
    rows={tuple(r["cell"]):r for r in report["rows"]}
    r=rows[CELL]
    require(r["disposition"]=="MATERIAL_HELD" and {tuple(p["key"]) for p in r["peers"]}==set(KEYS)
            and all((p["graphic"],p["direction"],p["role"])==(16026,6,"ItemShop") for p in r["peers"])
            and {o["id"] for o in r["current_occupants"]}=={"npc-placement:2584","npc-placement:2587"}
            and not r["current_visible_keys"] and not r["reserved"] and not r["active_warp"],"exact fifth shared source")
    for k,c in SINGLES:
        s=rows[c]
        require(s["disposition"]=="SINGLE_SOURCE_POSITION_REVIEW" and len(s["peers"])==1 and tuple(s["peers"][0]["key"])==k and not s["current_occupants"] and not s["current_visible_keys"],"exact single source gap")
    return rows

def audit(stack,pack,a):
    import tkinter as tk
    gate_pack=NpcVisualPack(a.pack)
    try:rows=select(position_audit(stack,gate_pack,a))
    finally:gate_pack.close()
    materials,statuses,images,_,_=decode_pairs([dict(graphic=16026,direction=6)],a.adrn,a.real,a.palette,a.spr_index,a.spr)
    pair=(16026,6);status=statuses[pair];material=materials.get(pair)
    material_matches=material is not None and bool(images) and all(str(i) in pack.images and pack.images[str(i)]==m for i,m in images.items())
    if material_matches:
        for i in images:pack.image(i)
    with TemporaryDirectory(prefix="stoneage-npc-fifth-shared-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=a.npc,saves=Path(tmp)))
        bind(pack,a.npc,a.server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(a.npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack);load_functions(facade,pack,a.npc,a.setup,a.itemset,a.activity,enemy_data=a.data)
        facade.new_game(1);reg=facade.coordinator.occupancy_registry;before=dict(reg.objects);gate=pack.live_gate
        require(len(before)==4312,"formal baseline")
        joins=replay_source_keys(a.npc,a.server,stack.npc_initial_occupancy,read(next(iter(PINS))))
        p=MapPosition(*CELL);seeds=[joins[k] for k in KEYS]
        require([s.placement_id for s in seeds]==[2584,2587] and all(s.spawn_integrity_eligible and s.position==p and s.functionset=="ItemShop" for s in seeds),"exact original seeds")
        objects=tuple(expected_object(s) for s in seeds)
        require(exact_occupants(reg.query(p).objects,objects),"exact live sources")
        draws=removed=changed=0
        if material_matches and status in ("STATIC_STRICT","SPR_ACTION_0_STRICT"):
            key=("residual-shared-appearance/11107",0)
            require(key not in gate.shared_appearances and all(key not in getattr(pack,n,{}) for n in ("texts","shops","exchanges","warps","services","enemies")),"disjoint noninteractive identity")
            v=visual_row(dict(key=key,floor=11107,point=[44,37],graphic=16026,direction=6,role="ItemShop",graphic_status="PAIR_REUSABLE_STRICT"),dict(graphic=16026,direction=6,status=status,material=material),pack.images)
            v["source_alternatives"]=KEYS
            root=tk.Tk();root.withdraw();canvas=tk.Canvas(root,width=960,height=640)
            rect=(44,37,44,37);size=(960,640);old=gate.shared_appearances
            try:
                gate.shared_appearances={**old,key:(p,objects)};pack.by_floor[11107].append(v)
                require(pack.draw(canvas,p,rect,size)==[key],"actual shared appearance")
                item,=canvas.find_withtag("npc_original_visual_reference")
                require(set(canvas.gettags(item))==({"npc_original_visual_reference","npc_original_animation_preview"} if v.get("frames") else {"npc_original_visual_reference"}),"noninteractive appearance");draws+=1
                for obj in objects:
                    try:
                        reg.remove(obj.object_id);canvas.delete("all")
                        require(not pack.source_present(key) and not pack.draw(canvas,p,rect,size),"removed source denied");removed+=1
                        reg.upsert(replace(obj,overable=not obj.overable))
                        require(not pack.source_present(key) and not pack.draw(canvas,p,rect,size),"changed source denied");changed+=1
                    finally:reg.upsert(obj)
            finally:
                gate.shared_appearances=old;pack.by_floor[11107].remove(v);root.destroy()
        topo=facade.coordinator.topology;reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
        singles=[]
        for key,cell in SINGLES:
            p=MapPosition(*cell)
            v=dict(key=key,floor=cell[0],x=cell[1],y=cell[2],graphic=10062,direction=6,role="Dengon")
            disposition,obj=qualification(v,topo,reg,stack.collision_router,reserved,stack.npc_initial_occupancy.overability_profile)
            probes=[]
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
                valid=topo.is_valid_position(q);occ=reg.query(q).objects if valid else ()
                allowed=stack.collision_router.routed_step_verdict(origin=q,destination=p).decision.allowed if valid else False
                probes.append(dict(neighbor=[q.x,q.y],valid=valid,occupied=bool(occ),entry_allowed=allowed))
            singles.append(dict(key=list(key),cell=list(cell),qualification=disposition,local_candidate_exists=obj is not None,neighbors=probes))
        require(reg.objects==before and (draws,removed,changed) in ((0,0,0),(1,2,2)),"restore formal baseline")
    return dict(schema="stoneage.character-npc.residual-fifth-shared-and-single-positions.r1",shared_cell=list(CELL),graphic=16026,direction=6,
                graphic_status=status,material=material,decoded_images=images,all_images_match_existing_pack=material_matches,
                actual_shared_draws=draws,removed_source_rejections=removed,changed_source_rejections=changed,
                represented_source_configs=2 if draws else 0,single_source_positions=singles,baseline_objects=4312,
                new_runtime_admissions=0,new_interactions=0,native_precedence_verified=False,quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data","real","palette","spr-index","spr"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
             owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
             inspect_stack=lambda s:audit(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
