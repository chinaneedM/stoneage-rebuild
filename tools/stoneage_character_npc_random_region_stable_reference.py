"""Opt-in owner-local random-region reference, stable across saves.

Select one cell using the exact source block digest as a deterministic
reference selector, not native rand. No native generation, respawn, callback
or quest semantics. All resources are decoded privately and kept in memory.
"""
from dataclasses import replace
from pathlib import Path
from collections import Counter
import json
from tools.stoneage_character_npc_random_region_isolated_visual import (
    KEY,RECT,REPORT_BYTES,REPORT_SHA,private_image,
)
from tools.stoneage_character_npc_visual_layer import exact,digest,require
from tools.stoneage_character_npc_generation_time_gate_replay import source
from tools.stoneage_character_npc_world_census import ROOT
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_random_region_map_gate import classify
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_singleplayer_domain import MapPosition

def select(cells,block_sha):
    require(bool(cells) and len(cells)==len(set(cells)) and len(block_sha)==64,"bounded distinct candidates")
    return cells[int(block_sha,16)%len(cells)]

def attach_reference(facade,pack,npc,report_path,adrn,real,palette):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    require((receipt["run_id"],receipt["job_id"])==(51294306735,158453096231),"exact source receipt")
    src=source(npc,receipt["result"])
    report=exact(Path(report_path).read_bytes(),REPORT_BYTES,REPORT_SHA)
    meta,image=private_image(report,adrn,real,palette)
    stack=facade.coordinator.stack;topology=facade.coordinator.topology
    manifest=stack.npc_initial_occupancy;router=stack.collision_router
    gate=pack.live_gate;initial=tuple(facade.initial_reference_objects)
    require(gate is not None and len(pack.shared_visual_keys)==4 and KEY not in gate.additions and KEY not in gate.seeds
            and KEY not in gate.shared_appearances and KEY not in {tuple(r["key"]) for r in pack.rows}
            and all(KEY not in getattr(pack,n,{}) for n in ("texts","shops","exchanges","warps","enemies","services")),
            "complete unified baseline and new noninteractive key")
    registry=RuntimeDynamicOccupancyRegistry();manifest.populate_registry(registry)
    for o in initial:
        require(o.object_id not in registry.objects,"unique baseline object");registry.upsert(o)
    require(len(registry.objects)==4312,"exact full registry before reference")
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
    cells=[];rows=[];counts=Counter()
    for y in range(RECT[1],RECT[3]+1):
        for x in range(RECT[0],RECT[2]+1):
            p=MapPosition(100,x,y);status=classify(p,topology,registry,router,reserved)
            rows.append([x,y,status]);counts[status]+=1
            if status=="LOCAL_RECIPROCAL_ENTRY":cells.append(p)
    require(counts=={"LOCAL_RECIPROCAL_ENTRY":6101,"NO_LOCAL_RECIPROCAL_ENTRY":115}
            and digest(json.dumps(rows,separators=(",",":")).encode())=="c89a39f7a2d1af385ccafb72183fd3cade4f7cc4ba4880f61dee08f26eba9a4e",
            "exact accepted candidate partition")
    p=select(cells,src["block_sha256"])
    images={**pack.images,"5879":meta}
    if "5879" in pack.images:
        require(pack.images["5879"]==meta and pack.image(5879).tobytes()==image.tobytes(),"no existing image mutation")
    row=visual_row(dict(key=KEY,floor=100,point=[p.x,p.y],graphic=16033,direction=4,role="ExChangeMan",graphic_status="PAIR_REUSABLE_STRICT"),report,images)
    status,obj=qualification(row,topology,registry,router,reserved,manifest.overability_profile)
    require(status=="QUALIFIED_TEMPORARY_ADDITION" and obj is not None,"qualified reference occupancy")
    obj=replace(obj,object_id="npc-random-region-reference",provenance="RECOVERED25_RANDOM_REGION_STABLE_REFERENCE_NOT_NATIVE_GENERATION")
    require(obj.object_id not in registry.objects,"one new reference object")
    # Publish only after all resource, source and occupancy checks.
    pack.images=images
    pack.private_extra_images={**getattr(pack,"private_extra_images",{}),5879:image}
    pack.rows=[*pack.rows,row];pack.by_floor[100].append(row)
    gate.additions={**gate.additions,KEY:obj}
    facade.initial_reference_objects=(*initial,obj)
    return obj

def smoke_reference(facade,pack,canvas,size,npc,assets):
    initial=facade.initial_reference_objects;old_rows=pack.rows;old_images=pack.images
    extras=getattr(pack,"private_extra_images",{});gate=pack.live_gate;additions=gate.additions
    before=dict(facade.coordinator.occupancy_registry.objects)
    require(len(before)==4312,"actual baseline registry")
    obj=attach_reference(facade,pack,npc,*assets);p=obj.position
    rect=(p.x,p.y,p.x,p.y);rounds=0;draws=0;negatives=0
    try:
        for ordinal in range(1,5):
            session=facade.new_game(ordinal)
            registry=facade.coordinator.occupancy_registry
            require(len(registry.objects)==4313 and all(registry.objects.get(k)==v for k,v in before.items())
                    and registry.query(p).objects==(obj,),"same one reference across new games")
            canvas.delete("all");require(pack.draw(canvas,p,rect,size)==[KEY],"actual reference image")
            items=canvas.find_withtag("npc_original_visual_reference")
            require(len(items)==1 and canvas.gettags(items[0])==("npc_original_visual_reference",),"noninteractive original visual")
            draws+=1
            registry.remove(obj.object_id);canvas.delete("all")
            require(not pack.source_present(KEY) and not pack.draw(canvas,p,rect,size),"source removal rejection")
            registry.upsert(obj);negatives+=1
            key="npc-random-reference-fixture-"+str(ordinal)
            facade.save_game(key,session);revision=facade.save_revision(key)
            require(facade.continue_game(key)==session and facade.save_revision(key)==revision
                    and facade.coordinator.occupancy_registry.query(p).objects==(obj,),"stable reference through save restore")
            rounds+=1
        return dict(schema="stoneage.character-npc.random-region-stable-reference.r1",
                    candidate_cells=6101,reference_position=[100,p.x,p.y],actual_draws=draws,
                    actual_birth_save_round_trips=rounds,source_removal_rejections=negatives,
                    reference_objects=1,reference_visuals=1,reference_only=True,
                    native_random_spawn_verified=False,new_interactions=0,quest_unlocked=False,combat_enabled=False)
    finally:
        facade.initial_reference_objects=initial;pack.rows=old_rows;pack.images=old_images
        pack.private_extra_images=extras;gate.additions=additions
        pack.by_floor[100]=[r for r in pack.by_floor[100] if tuple(r["key"])!=KEY]
        facade.coordinator.occupancy_registry.remove(obj.object_id);canvas.delete("all")
        require(facade.coordinator.occupancy_registry.objects==before,"restored baseline after reference fixture")
