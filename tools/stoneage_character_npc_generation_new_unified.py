"""Prepare 63 independently accepted new visual references; opt-in private pack.
No callback, native generation, combat, quest, or user save migration.
"""
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require,read,PINS
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_generation_new_visual_candidate import material_rows
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_singleplayer_domain import MapPosition

def accepted(proof):
    r=proof["result"]
    require(proof["run_id"]==51304429523 and proof["job_id"]==158487386762 and
            (r["candidate_visuals"],r["reused_existing"],r["temporary_additions"],r["held"],
             r["removed_source_rejections"],r["isolated_birth_save_round_trips"],r["private_new_images_verified"])==
            (63,56,7,19,63,4,191) and r["production_admissions"]==0 and not r["quest_unlocked"],
            "accepted exact isolated new graphic fixture")
    return r

def prepare(facade,pack,npc,roles,villages,prior_rows,prior_new,prior_reused):
    report=getattr(pack,"generation_graphics",None)
    if report is None:
        return {},{},{},dict(added_visual_references=0,private_extension_present=False,quest_unlocked=False)
    proof=accepted(pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-NEW-VISUAL-CI-20261223.json","e4d8d14162cb7f267d5a8520cb50fa66ef696bc4"))
    src=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    source={tuple(r["key"]):r for r in src["result"]["source_rows"] if r["time_status"]=="MISSING"}
    wanted=material_rows(report,source)
    require(len(source)==147 and len(pack.images)==(1714 if getattr(pack,"template_graphics",None) is not None else 1427),"exact expanded private image scope")
    stack=facade.coordinator.stack;manifest=stack.npc_initial_occupancy
    npc=Path(npc).resolve();joins=replay_source_keys(npc,npc.parent/"map",manifest,read(next(iter(PINS))))
    registry=RuntimeDynamicOccupancyRegistry();manifest.populate_registry(registry)
    existing=tuple(facade.initial_reference_objects)+tuple(roles.values())+tuple(prior_new.values())
    for obj in existing:
        require(obj.object_id not in registry.objects,"duplicate baseline object")
        registry.upsert(obj)
    require(len(registry.objects)==4264 and all(registry.objects.get(o.object_id)==o for o in (*villages.values(),*prior_reused.values())),"current complete occupancy baseline")
    before=dict(registry.objects)
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in existing),*(o.position for o in prior_reused.values())}
    gate=pack.live_gate;known={tuple(v["key"]) for v in pack.rows}|set(prior_rows)
    prepared={};new={};reused={};results=[]
    for row,v in wanted:
        key=tuple(row["key"]);p=MapPosition(row["floor"],*row["point"])
        require(key not in known and key not in gate.seeds and key not in gate.additions and key not in roles and key not in villages,"disjoint source identity")
        obj=None
        if row["existing_fixed_source_keys"] or row["same_batch_cell_count"]!=1:
            status="SOURCE_CELL_OVERLAP"
        elif row["role"] not in manifest.overability_profile.rules:
            status="ROLE_NOT_CLOSED"
        elif key in joins:
            seed=joins[key];w=expected_object(seed)
            if seed.spawn_integrity_eligible and w.position==p and seed.functionset==row["role"] and registry.query(p).objects==(w,) and p not in reserved and facade.coordinator.topology.active_warp_at(p) is None:
                status="REUSED_EXISTING_SEED";obj=w;reused[key]=w
            else:status="EXISTING_SEED_NOT_UNIQUE_OR_ELIGIBLE"
        else:
            status,obj=qualification(v,facade.coordinator.topology,registry,stack.collision_router,reserved,manifest.overability_profile)
            if obj is not None:
                require(obj.object_id not in before and obj.overable,"new visual object identity")
                new[key]=obj
        if obj is not None:
            require(p not in reserved,"unique candidate position")
            reserved.add(p);prepared[key]=v
        results.append(dict(key=list(key),floor=row["floor"],point=row["point"],role=row["role"],status=status))
    require(results==proof["rows"] and len(prepared)==63 and len(reused)==56 and len(new)==7 and registry.objects==before,"accepted candidate partition")
    require(len({o.object_id for o in (*new.values(),*reused.values())})==63,"unique source identities")
    return prepared,new,reused,dict(added_visual_references=63,reused_existing_entities=56,new_reference_objects=7,
                                   held=19,private_extension_present=True,new_interactions=0,
                                   native_generation_verified=False,quest_unlocked=False)
