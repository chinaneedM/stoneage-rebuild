"""Owner-local additive fixed NPC mode on the accepted 1067 world.

Recompute the exact accepted 374/380 partition before admitting any objects.
Never change old map save directories or native NPC callbacks.
"""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from tools.stoneage_character_npc_fixed_occupancy import qualification,digest,require
from tools.stoneage_character_npc_live_visual import bind
from tools.stoneage_character_npc_visual_layer import NpcVisualPack
from tools.stoneage_map_world_start import apply_expansion_admissions
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_village_npc_reference import load_village_npc_references,load_village_npc_occupancy
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_singleplayer_domain import MapPosition

PARTITION_SHA="84100b825df479eced128e607a303d3c06ea941fdd8231bce37d28ce5a556a15"

def attach(facade,pack):
    """Prepare before a new/load command; no live registry mutation here."""
    gate=pack.live_gate
    require(gate is not None and len(gate.seeds)==1368 and not gate.additions,
            "fixed mode requires pristine accepted existing bindings")
    stack=facade.coordinator.stack
    topology=facade.coordinator.topology
    require(len(topology.maps)==1067 and 147 not in topology.maps,"canonical 1067 scope")
    manifest=stack.npc_initial_occupancy
    registry=RuntimeDynamicOccupancyRegistry()
    manifest.populate_registry(registry)
    existing=tuple(facade.initial_reference_objects)
    for obj in existing:
        require(obj.object_id not in registry.objects,"initial reference duplicates baseline")
        registry.upsert(obj)
    require(len(registry.objects)==3854,"old reference baseline")
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in existing)}
    wanted={tuple(row[:2]) for row in gate.source_rows if row[-1]=="no_existing_key_known_role"}
    require(len(wanted)==380,"accepted missing-role denominator")
    additions={};rows=[];held=[]
    for row in pack.rows:
        key=tuple(row["key"])
        if key not in wanted:continue
        status,obj=qualification(row,topology,registry,stack.collision_router,reserved,manifest.overability_profile)
        if obj is None:held.append([*key,status]);continue
        require(obj.object_id not in registry.objects and key not in additions,"source admission collision")
        additions[key]=obj;reserved.add(obj.position)
        rows.append([*key,obj.position.floor_id,obj.position.x,obj.position.y,obj.object_id,obj.overable,obj.provenance])
    require(len(additions)==374 and len(held)==6 and all(o.overable for o in additions.values()) and
            digest(json.dumps([rows,held],separators=(",",":"),sort_keys=True).encode())==PARTITION_SHA,
            "accepted fixed occupancy partition drift")
    require(len({o.object_id for o in additions.values()})==374,"fixed object identity")
    facade.initial_reference_objects=existing+tuple(additions.values())
    gate.additions=additions
    return additions

def smoke(stack,pack,npc,server,*,role_gap=False,position_gap=False,generation_frontier=None,new_graphics=None):
    import tkinter as tk
    from tools.stoneage_character_npc_text_reference import load_texts,reference_tag,choose_text
    manifest=stack.npc_initial_occupancy
    existing=load_village_npc_occupancy(npc,load_village_npc_references(npc),manifest.overability_profile)
    with TemporaryDirectory(prefix="stoneage-fixed-live-") as tmp:
        c=LocalRuntimeSessionCoordinator(stack=stack,persistence=LocalFilesystemPersistenceStore(Path(tmp)))
        f=LocalApplicationFacade(c,initial_reference_objects=existing)
        bind(pack,npc,server,lambda:c.occupancy_registry)
        pack.texts,_=load_texts(npc,pack.rows,expanded=True,boards=True)
        before=dict(c.occupancy_registry.objects)
        added=attach(f,pack)
        require(c.occupancy_registry.objects==before,"attach must not mutate current registry")
        for i in range(1,5):
            session=f.new_game(i)
            require(session.player_position==stack.create_fresh_start(i).position,"unchanged birth")
            old=dict(c.occupancy_registry.objects)
            require(len(old)==4228 and all(pack.source_present(k) for k in added),"fixed session identity")
            f.save_game("candidate",session)
            require(f.continue_game("candidate")==session and c.occupancy_registry.objects==old,
                    "fixed mode temporary save round trip")
        root=tk.Tk();canvas=tk.Canvas(root,width=960,height=640);canvas.pack()
        counts=Counter();text_live=0;options_live=0;board_breaks=0
        try:
            for row in pack.rows:
                key=tuple(row["key"]);p=MapPosition(row["floor"],row["x"],row["y"])
                canvas.delete("all");keys=pack.draw(canvas,p,(p.x,p.y,p.x,p.y),(960,640))
                if key in added or key in pack.live_gate.seeds:
                    require(keys==[key] and len(canvas.find_withtag("npc_original_visual_reference"))==1,"actual live Tk image")
                    counts["new" if key in added else "existing"]+=1
                    if key in pack.texts:
                        text_row=pack.texts[key]
                        require(len(canvas.find_withtag(reference_tag(key)))==1,"live text source tag")
                        text_live+=1
                        for i,option in enumerate(text_row["options"]):
                            require(choose_text(text_row,choose=lambda v,i=i:v[i])==option,"live original text selection")
                            options_live+=1
                        if text_row["role"]=="SignBoard":board_breaks+=text_row["text"].count("\n")
                else:
                    require(not keys,"unqualified source drawn");counts["held"]+=1
            require(counts=={"new":374,"existing":1368,"held":42},"live visual partition")
            require(text_live==511 and options_live==1001 and board_breaks==460,"exact live text and board partition")
            key,obj=next(iter(added.items()))
            c.occupancy_registry.remove(obj.object_id)
            require(not pack.source_present(key),"deleted fixed entity rejected")
            c.occupancy_registry.upsert(obj)
            require(pack.source_present(key),"restored fixed entity")
            root.update_idletasks()
            role_result=None
            if role_gap:
                from tools.stoneage_character_npc_fixed_role_candidate import smoke as role_smoke
                role_result=role_smoke(f,pack,stack,npc,canvas)
            position_result=None
            if position_gap:
                from tools.stoneage_character_npc_position_gap import smoke as position_smoke
                position_result=position_smoke(f,pack,stack,npc,server,canvas)
            generation_result=None
            if generation_frontier is not None:
                from tools.stoneage_character_npc_generation_reuse_candidate import smoke as generation_smoke
                generation_result=generation_smoke(f,pack,stack,npc,server,canvas,generation_frontier)
            new_graphics_result=None
            if new_graphics is not None:
                from tools.stoneage_character_npc_generation_new_visual_candidate import smoke as new_graphics_smoke
                new_graphics_result=new_graphics_smoke(f,pack,stack,npc,server,canvas,*new_graphics)
        finally:root.destroy()
        result=dict(schema="stoneage.character-npc.fixed-live.r1",partition_sha256=PARTITION_SHA,
                    actual_tk_existing=1368,actual_tk_added=374,held=42,
                    temporary_birth_save_round_trips=4,temporary_registry_objects=4228,
                    actual_tk_live_text_tags=text_live,live_original_alternatives_checked=options_live,
                    live_board_linebreaks_checked=board_breaks,actual_dialogue_window_verified=False,
                    attach_did_not_mutate_current_registry=True,deleted_fixed_entity_rejected=True,
                    actual_full_map_scene_and_walk_verified=False,native_callbacks_enabled=False,
                    user_save_modified=False,quest_unlocked=False,raw_assets_published=False)
        if role_gap:result["additional_role_candidate"]=role_result
        if position_gap:result["position_gap_candidate"]=position_result
        if generation_frontier is not None:result["generation_reuse_candidate"]=generation_result
        if new_graphics is not None:result["generation_new_visual_candidate"]=new_graphics_result
        return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--role-gap",action="store_true")
    p.add_argument("--position-gap",action="store_true")
    p.add_argument("--generation-frontier",type=Path)
    p.add_argument("--new-graphics",type=Path,nargs=4,metavar=("REPORT","ADRN","REAL","PALETTE"))
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    try:
        r=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:smoke(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a.npc,a.server,role_gap=a.role_gap,position_gap=a.position_gap,generation_frontier=a.generation_frontier,new_graphics=a.new_graphics))
        print(json.dumps(r["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
