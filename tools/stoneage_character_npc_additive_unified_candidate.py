"""Opt-in joint runtime candidate for 41 previously isolated original visuals.

A fresh exact original accumulator replay is required. This is a singleplayer
reference policy, not full native initialization or transport execution.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_visual_layer import exact,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_map_world_shop import SHOP

COUNTS={"npcgen_mugon":2,"npcgen_quiz":21,"transman":6,"Airplane":5,"Bus":7}

def validate_replay(r):
    require(r["schema"]=="stoneage.character-npc.walk-object-flag-replay.r1" and
            r["original_combined_getter_accumulator_cases"]==216 and r["default_records"]==54
            and r["original_getter_executed"] and r["original_accumulator_executed"]
            and r["case_counts"]=={"bit1_initial0_acc0":54,"bit1_initial1_acc1":54,
                                  "bit0_initial0_acc1":54,"bit0_initial1_acc1":54}
            and not r["complete_movement_executed"] and not r["native_overability_verified"]
            and r["new_runtime_admissions"]==0 and not r["quest_unlocked"],"exact original accumulator replay")

def prepare(facade,pack,npc,roles,villages,generation_rows,generation_new,generation_reused,template_rows,template_reused):
    proof=getattr(pack,"additive_collision_replay",None)
    if proof is None:return {},{},dict(added_visual_references=0,quest_unlocked=False)
    validate_replay(proof)
    require(len(template_rows)==86 and len(pack.images)==1714,"complete optional template extension")
    t=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TEMPLATE-ADDITIVE-CI-20261223.json","4634e978eda12a1813e2e30850fb5490c8f41b9c")["result"]
    q=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TRANSPORT-VISUAL-CI-20261223.json","926b1d42396c2136d8df5cd45974581453dd3b13")["result"]
    for accepted,n in ((t,29),(q,12)):
        require(accepted["candidate_visuals"]==accepted["temporary_additions"]==accepted["removed_source_rejections"]==n
                and accepted["isolated_birth_save_round_trips"]==4 and accepted["production_admissions"]==0
                and not accepted["quest_unlocked"],"exact accepted isolated display")
    tp={tuple(x["key"]):x for x in pack.template_placement["rows"]}
    gp=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TRANSPORT-PLACEMENT-CI-20261223.json","c0a3abf12679e38994e6acc25addb3f684a6a7ef")["result"]
    tr={tuple(x["key"]):x for x in gp["rows"]}
    src=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TRANSPORT-SOURCE-CI-20261223.json","c3c3f1e0cc7e92e23837310d0e87de7de01f4466")["result"]
    source_transport={tuple(x["key"]):x for x in src["rows"]}
    wanted=[]
    for x in t["rows"]:
        row=tp[tuple(x["key"])];require(row["template_token"]==x["template_token"],"template role identity")
        wanted.append((dict(row,role=row["template_token"]),row["block_sha256"]))
    for x in q["rows"]:
        key=tuple(x["key"]);row=tr[key];a=source_transport[key]
        require(row["role"]==x["role"]==a["role"] and row["point"]*2==a["birth_rect"],"transport source identity")
        wanted.append((row,a["block_sha256"]))
    require(len(wanted)==41 and Counter(r["role"] for r,_ in wanted)==COUNTS,"exact additive roles")
    old=exact(pack.archive.read("npc-graphics-report.json"),GRAPHICS_BYTES,GRAPHICS_SHA)
    pairs={}
    for report,field in ((old,"rows"),(pack.generation_graphics,"pairs"),(pack.template_graphics,"pairs")):
        for r in report[field]:
            key=(r["graphic"],r["direction"])
            if key in pairs:require((r["status"],r["material"])==(pairs[key]["status"],pairs[key]["material"]),"same original material")
            pairs[key]=r
    stack=facade.coordinator.stack;registry=RuntimeDynamicOccupancyRegistry()
    stack.npc_initial_occupancy.populate_registry(registry)
    existing=tuple(facade.initial_reference_objects)+tuple(roles.values())+tuple(generation_new.values())
    for obj in existing:
        require(obj.object_id not in registry.objects,"duplicate baseline")
        registry.upsert(obj)
    before=dict(registry.objects)
    require(len(before)==4271 and all(before.get(o.object_id)==o for o in (*villages.values(),*generation_reused.values(),*template_reused.values())),"exact unified baseline")
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in existing)}
    known={tuple(v["key"]) for v in pack.rows}|set(roles)|set(villages)|set(generation_rows)|set(template_rows)
    ix=read(next(iter(PINS)));source=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    npc=Path(npc).resolve();rows={};objects={}
    profile=SimpleNamespace(rule_for_functionset=lambda role:SimpleNamespace(initial_overable=True if role in COUNTS else None))
    for row,block in wanted:
        key=tuple(row["key"]);ref,_=key;s=source[key]
        require(key not in known and key not in rows and row["occupancy_status"]=="GEOMETRY_CLEAR_ROLE_PENDING" and not row["other_source_keys"] and row["qualified_neighbor_count"]>0,"disjoint clear source")
        raw=owner_path(npc,ref).read_bytes();file=files[ref]
        require((len(raw),sha256(raw).hexdigest())==(file[1],file[2]) and sha256(raw[s[2]:s[3]]).hexdigest()==s[4]==block and (s[5],s[6],s[10])==(row["floor"],row["graphic"],row["direction"]),"exact original source and geometry")
        v=visual_row(dict(row,graphic_status="PAIR_REUSABLE_STRICT"),pairs[(row["graphic"],row["direction"])],pack.images)
        status,obj=qualification(v,facade.coordinator.topology,registry,stack.collision_router,reserved,profile)
        require(status=="QUALIFIED_TEMPORARY_ADDITION" and obj is not None and obj.object_id not in before and obj.overable,"joint candidate qualification")
        reserved.add(obj.position);rows[key]=v;objects[key]=obj
    require(len(rows)==len(objects)==41 and len({v.object_id for v in objects.values()})==41 and registry.objects==before,"exact joint additive extent")
    return rows,objects,dict(added_visual_references=41,new_reference_objects=41,new_interactions=0,
                             collision_policy="SOURCE_SUPPORTED_SINGLEPLAYER_REFERENCE_CANDIDATE",
                             native_overability_verified=False,native_transport_execution_verified=False,quest_unlocked=False)
