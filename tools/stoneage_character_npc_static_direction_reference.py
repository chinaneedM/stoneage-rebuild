"""Opt-in five original static reference visuals; raw direction retained.

The exact static image is identical in all eight legal direction queries.
This is a local reference appearance, not a corrected native direction.
The fifth reference is independently qualified; its native seed stays quarantined.
"""
from pathlib import Path
from dataclasses import replace
from collections import Counter
from tools.stoneage_character_npc_conditional_direction_position import KEYS,fixed_cell,material
from tools.stoneage_character_npc_fifth_invariant_static_position import KEY as FIFTH_KEY,select,seed_gate,visual_only_eligible
from tools.stoneage_character_npc_direction_parser_replay import originals
from tools.stoneage_character_npc_visual_layer import exact,require,SPAWN_BYTES,SPAWN_SHA
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_world_census import ROOT,PINS,read
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP

BYTES=5308
SHA="2edc081210dd877106bebb87cbf73aeba5ece8b9f3930d5ce24c9a15f1a0267f"
EXPECTED=((31702,24,18),(31702,20,43),(31703,16,21),(3000,50,62),(21009,46,43))

def static_rows(report):
    require(report["strict_invariant_rows"]==5 and report["strict_invariant_out_of_range"]==1 and report["probed_pairs"]==32,"exact static invariant scope")
    rows={tuple(r["key"]):r for r in report["rows"]}
    result=[rows[k] for k in KEYS]
    require([r["static_index"] for r in result]==[4766,4766,4767,4766]
            and all(r["status"]=="DIRECTION_INDEPENDENT_STATIC" and r["raw_direction"] is None for r in result),"four accepted static references")
    return [*result,select(report)]

def attach_static(facade,pack,npc,server,report_path,adrn,real,palette):
    report=exact(Path(report_path).read_bytes(),BYTES,SHA)
    rows=static_rows(report)
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-RESIDUAL-DIRECTION-CI-20261223.json","8b620364d9113dfcd098aee8bcf285a6d0adf518")
    require((proof["run_id"],proof["job_id"])==(51334278692,158589086743),"exact residual receipt")
    originals(npc,proof["result"])
    spawn=exact(pack.archive.read("npc-spawn-report.json"),SPAWN_BYTES,SPAWN_SHA)
    ix={(r["source_ref"],r["ordinal"]):r for r in spawn["candidates"]+spawn["held"]}
    require(len(ix)==4985,"exact source census")
    pixels=material(report,adrn,real,palette)
    stack=facade.coordinator.stack;topology=facade.coordinator.topology;manifest=stack.npc_initial_occupancy
    gate=pack.live_gate;initial=tuple(facade.initial_reference_objects)
    require(gate is not None and len(pack.shared_visual_keys)==4,"unified live reference required")
    reg=RuntimeDynamicOccupancyRegistry();manifest.populate_registry(reg)
    for obj in initial:
        require(obj.object_id not in reg.objects,"baseline identity");reg.upsert(obj)
    require(len(reg.objects) in (4312,4313),"exact full baseline")
    joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
    known={tuple(r["key"]) for r in pack.rows}
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
    images={**pack.images,**report["images"]}
    for k,m in report["images"].items():
        if k in pack.images:require(m==pack.images[k] and pack.image(int(k)).tobytes()==pixels[int(k)].tobytes(),"existing image unchanged")
    prepared=[];objects={};new=[]
    for r,cell in zip(rows,EXPECTED):
        k=tuple(r["key"]);s=ix[k];p=MapPosition(*cell)
        require(fixed_cell(s)==cell and sum(fixed_cell(t)==cell for t in ix.values())==1
                and (s["graphic"],s["direction"])==(r["graphic"],r["raw_direction"])
                and k not in known and k not in gate.seeds and k not in gate.additions and k not in gate.shared_appearances
                and all(k not in getattr(pack,n,{}) for n in ("texts","shops","exchanges","warps","enemies","services")),
                "exact unique noninteractive source position")
        i=r["static_index"];v=dict(key=k,floor=p.floor_id,x=p.x,y=p.y,graphic=r["graphic"],direction=r["raw_direction"],
                parsed_direction=r["accepted_parser_value"],direction_independent_static=True,role=s["role"],kind="STATIC_ADRN",
                index=i,offset=images[str(i)]["offset"])
        if k==FIFTH_KEY:
            seed=joins[k];candidate=expected_object(seed);intent=manifest.projection.by_placement[seed.placement_id]
            occupants=reg.query(p).objects
            flags,_=seed_gate(seed.spawn_integrity_eligible,candidate.position==p,occupants==(candidate,),p in reserved,topology.active_warp_at(p) is not None)
            require((seed.placement_id,intent.raw_direction,seed.functionset)==(2566,46,"SignBoard")
                    and visual_only_eligible(intent.spawn_integrity_issues,flags,occupants,candidate.object_id in reg.objects),
                    "exact direction-only native quarantine remains intact")
            status,obj=qualification(v,topology,reg,stack.collision_router,reserved,manifest.overability_profile)
            require(status=="QUALIFIED_TEMPORARY_ADDITION" and obj is not None,"exact independently qualified static reference")
            obj=replace(obj,provenance="RECOVERED25_DIRECTION46_STATIC_REFERENCE_NATIVE_SEED_QUARANTINED")
            require(obj.object_id!=candidate.object_id and obj.object_id not in reg.objects,"separate reference identity")
            reg.upsert(obj);new.append(obj)
        elif k in joins:
            seed=joins[k];obj=expected_object(seed)
            require(seed.spawn_integrity_eligible and obj.position==p and reg.query(p).objects==(obj,) and p not in reserved
                    and topology.active_warp_at(p) is None,"exact existing source occupant")
        else:
            status,obj=qualification(v,topology,reg,stack.collision_router,reserved,manifest.overability_profile)
            require(status=="QUALIFIED_TEMPORARY_ADDITION" and obj is not None,"exact local reference qualification")
            obj=replace(obj,provenance="RECOVERED25_DIRECTION_INDEPENDENT_STATIC_REFERENCE")
            require(obj.object_id not in reg.objects,"new local reference identity");reg.upsert(obj);new.append(obj)
        prepared.append(v);objects[k]=obj
    require(len(new)==2 and len(objects)==5 and "npc-placement:2566" not in reg.objects,"three reused, two new references, original quarantine intact")
    pack.images=images;pack.private_extra_images={**getattr(pack,"private_extra_images",{}),**pixels}
    pack.rows=[*pack.rows,*prepared]
    for row in prepared:pack.by_floor[row["floor"]].append(row)
    gate.additions={**gate.additions,**objects}
    facade.initial_reference_objects=(*initial,*new)
    return objects

def smoke_static(facade,pack,canvas,size,npc,server,assets,random_assets):
    initial=facade.initial_reference_objects;old_rows=pack.rows;old_images=pack.images
    extra=getattr(pack,"private_extra_images",{});gate=pack.live_gate;adds=gate.additions
    floors={k:list(v) for k,v in pack.by_floor.items()}
    before=dict(facade.coordinator.occupancy_registry.objects)
    require(len(before)==4312,"exact formal baseline")
    draws=negatives=saves=0;random_draws=0
    try:
        random_obj=None
        if random_assets:
            from tools.stoneage_character_npc_random_region_stable_reference import attach_reference
            random_obj=attach_reference(facade,pack,npc,*random_assets)
        objects=attach_static(facade,pack,npc,server,*assets)
        for ordinal in range(1,5):
            session=facade.new_game(ordinal);reg=facade.coordinator.occupancy_registry
            require(len(reg.objects)==4314+int(random_obj is not None) and "npc-placement:2566" not in reg.objects and all(reg.objects.get(k)==v for k,v in before.items()),"preserve all baseline entities")
            for key,obj in objects.items():
                p=obj.position;rect=(p.x,p.y,p.x,p.y)
                require(reg.query(p).objects==(obj,),"exact current source occupant")
                canvas.delete("all");require(pack.draw(canvas,p,rect,size)==[key],"actual static reference draw")
                items=canvas.find_withtag("npc_original_visual_reference")
                require(len(items)==1 and canvas.gettags(items[0])==("npc_original_visual_reference",),"no interaction tags");draws+=1
                reg.remove(obj.object_id);canvas.delete("all")
                require(not pack.source_present(key) and not pack.draw(canvas,p,rect,size),"removed source rejection");negatives+=1
                reg.upsert(obj)
            if random_obj:
                from tools.stoneage_character_npc_random_region_isolated_visual import KEY
                p=random_obj.position;canvas.delete("all")
                require(pack.draw(canvas,p,(p.x,p.y,p.x,p.y),size)==[KEY],"combined random reference draw")
                random_draws+=1
            k="npc-static-reference-fixture-"+str(ordinal);facade.save_game(k,session);revision=facade.save_revision(k)
            require(facade.continue_game(k)==session and facade.save_revision(k)==revision,"same save state")
            require(all(facade.coordinator.occupancy_registry.query(o.position).objects==(o,) for o in objects.values()) and "npc-placement:2566" not in facade.coordinator.occupancy_registry.objects,"reference state restored; native seed still quarantined")
            saves+=1
        return dict(schema="stoneage.character-npc.static-direction-reference.r1",added_reference_visuals=5,new_reference_entities=2,reused_entities=3,
                    actual_draws=draws,source_removal_rejections=negatives,actual_birth_save_round_trips=saves,combined_random_draws=random_draws,
                    combined_reference_visuals=2017+5+int(random_obj is not None),original_raw_direction_preserved=True,original_quarantine_retained=True,
                    native_final_direction_verified=False,new_interactions=0,quest_unlocked=False,combat_enabled=False)
    finally:
        facade.initial_reference_objects=initial;pack.rows=old_rows;pack.images=old_images;pack.private_extra_images=extra
        gate.additions=adds;pack.by_floor.clear();pack.by_floor.update(floors)
        reg=facade.coordinator.occupancy_registry
        for k in set(reg.objects)-set(before):reg.remove(k)
        require(reg.objects==before,"restore formal registry");canvas.delete("all")
