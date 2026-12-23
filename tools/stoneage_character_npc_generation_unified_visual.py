"""Prepare 54 independently tested source graphics for the unified reference.

No original generation callbacks, autonomous movement, new interaction or
quest/battle behavior. Recompute all accepted source identities and reject
changes before publication. Missing-time native loader execution is not claimed.
"""
from collections import Counter
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require,read,PINS
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_generation_reuse_candidate import exact,visual_row,GRAPHIC_BYTES,GRAPHIC_SHA
from tools.stoneage_character_npc_generation_loader_frontier import graphic_frontier
from tools.stoneage_character_npc_visual_layer import SPAWN_BYTES,SPAWN_SHA
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_singleplayer_domain import MapPosition

def accepted_receipt(proof):
    result=proof["result"]
    require(proof["run_id"]==51298733893 and proof["job_id"]==158468041172 and
            result["candidate_visuals"]==54 and result["reused_existing"]==43 and
            result["temporary_additions"]==11 and result["held"]==2 and
            result["removed_source_rejections"]==54 and result["isolated_birth_save_round_trips"]==4 and
            result["production_admissions"]==0 and not result["quest_unlocked"],
            "accepted exact temporary visual fixture")
    return result

def prepare(facade,pack,npc,additional_roles,reused_villages):
    accepted=accepted_receipt(pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-REUSE-CI-20261223.json","c18392f8b546aafe109137b964a8807af3cfb503"))
    src=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    missing=[r for r in src["result"]["source_rows"] if r["time_status"]=="MISSING"]
    require(len(missing)==147 and all(r["retained_cap_projection"]==1 and r["birth_rect"][:2]==r["birth_rect"][2:] for r in missing),"exact single cell sources")
    spawn=exact(pack.archive.read("npc-spawn-report.json"),SPAWN_BYTES,SPAWN_SHA)
    graphics=exact(pack.archive.read("npc-graphics-report.json"),GRAPHIC_BYTES,GRAPHIC_SHA)
    rows=graphic_frontier(missing,spawn,graphics)
    require(Counter(r["graphic_status"] for r in rows)=={"PAIR_REUSABLE_STRICT":56,"PAIR_NOT_PREVIOUSLY_QUALIFIED":90,"RAW_DIRECTION_HELD":1},"exact pair coverage")
    pairs={(r["graphic"],r["direction"]):r for r in graphics["rows"]}
    stack=facade.coordinator.stack;manifest=stack.npc_initial_occupancy
    npc=Path(npc).resolve();server=npc.parent/"map"
    joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
    registry=RuntimeDynamicOccupancyRegistry();manifest.populate_registry(registry)
    existing=tuple(facade.initial_reference_objects)+tuple(additional_roles.values())
    for obj in existing:
        require(obj.object_id not in registry.objects,"duplicate baseline occupancy")
        registry.upsert(obj)
    require(len(registry.objects)==4253 and all(registry.objects.get(o.object_id)==o for o in reused_villages.values()),"exact unified baseline")
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in existing)}
    existing_keys={tuple(v["key"]) for v in pack.rows}
    gate=pack.live_gate;prepared={};new={};reused={};report=[]
    before=dict(registry.objects)
    for row in rows:
        if row["graphic_status"]!="PAIR_REUSABLE_STRICT":continue
        key=tuple(row["key"]);p=MapPosition(row["floor"],*row["point"])
        require(key not in existing_keys and key not in gate.seeds and key not in gate.additions and key not in additional_roles and key not in reused_villages,"disjoint visual identity")
        v=visual_row(row,pairs[(row["graphic"],row["direction"])],pack.images)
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
            require(p not in reserved,"generation reference position already reserved")
            reserved.add(p);prepared[key]=v
        report.append(dict(key=list(key),floor=row["floor"],point=row["point"],role=row["role"],status=status))
    require(report==accepted["rows"] and len(prepared)==54 and len(reused)==43 and len(new)==11 and registry.objects==before,"exact accepted isolated candidate requalification")
    require(len({o.object_id for o in (*new.values(),*reused.values())})==54,"unique generation reference objects")
    return prepared,new,reused,dict(added_visual_references=54,reused_existing_entities=43,
                                    new_reference_objects=11,held=2,new_interactions=0,
                                    original_native_generation_verified=False,quest_unlocked=False)
