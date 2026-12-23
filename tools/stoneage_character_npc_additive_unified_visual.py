"""Source-backed singleplayer display policy for 41 previously isolated NPCs.
Original getter/accumulator slices support overable=True; complete native
initialization and movement remain unverified. No functional callbacks.
"""
from hashlib import sha256
from pathlib import Path
from collections import Counter
from types import SimpleNamespace
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_visual_layer import exact,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_character_npc_template_placement_preflight import source_shape
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_map_world_shop import SHOP

ROLES={"npcgen_mugon":2,"npcgen_quiz":21,"transman":6,"Airplane":5,"Bus":7}

def digest(raw):return sha256(raw).hexdigest()

def receipt(name,sha):
    return pinned(ROOT/("STONEAGE-CHARACTER-NPC-"+name+"-CI-20261223.json"),sha)["result"]

def policy(role):
    require(role in ROLES,"exact limited source-backed role")
    return SimpleNamespace(initial_overable=True)

def verify_evidence():
    collision=receipt("WALK-OBJECT-FLAG-REPLAY","152680559502c0539c3b39757ab9f27d7393bca2")
    require(collision["original_combined_getter_accumulator_cases"]==216 and collision["case_counts"]==
            {"bit0_initial0_acc1":54,"bit0_initial1_acc1":54,"bit1_initial0_acc0":54,"bit1_initial1_acc1":54}
            and collision["original_getter_executed"] and collision["original_accumulator_executed"]
            and not collision["complete_movement_executed"],"exact original collision accumulator")
    default=receipt("TEMPLATE-TYPE-FLAGS","6f3f6d80bcfa2ffd741778e7613188140e5eea41")
    require(default["table_record_count"]==53 and default["flag_byte_counts"]=={"3f8000":53}
            and default["fallback"]["flag_bytes"]=="3f8000" and default["fallback"]["bit3"],"exact original default records")
    init=receipt("TEMPLATE-INIT-FLAGS","69290f5e9ff35372e79fa1d77d507078ecf844cf")
    require(init["registered_roles"]==5 and all(not r["flag_calls"] and not r["indirect_calls"] for r in init["role_summary"].values()),"exact original init screen")
    return default

def prepare(facade,pack,npc,roles,villages,generation_rows,generation_new,generation_reused,template_rows,template_reused):
    if not template_rows:return {},{},dict(added_visual_references=0,quest_unlocked=False)
    verify_evidence()
    ta=receipt("TEMPLATE-ADDITIVE","4634e978eda12a1813e2e30850fb5490c8f41b9c")
    tr=receipt("TRANSPORT-VISUAL","b791f29670d6fa54edcd558f7c1c991fa5794464")
    require(all(r["candidate_visuals"]==r["temporary_additions"]==r["removed_source_rejections"]==n
                and r["isolated_birth_save_round_trips"]==4 and r["production_admissions"]==0
                for r,n in ((ta,29),(tr,12))),"exact isolated visual acceptance")
    a={tuple(r["key"]):r for r in ta["rows"]};b={tuple(r["key"]):r for r in tr["rows"]}
    require(len(a)==29 and len(b)==12 and not a.keys()&b.keys(),"disjoint 41 source keys")
    pp=receipt("TRANSPORT-PLACEMENT","c0a3abf12679e38994e6acc25addb3f684a6a7ef")
    transport={tuple(r["key"]):r for r in pp["rows"]}
    src=receipt("TRANSPORT-SOURCE","c3c3f1e0cc7e92e23837310d0e87de7de01f4466")
    transport_src={tuple(r["key"]):r for r in src["rows"]}
    placements={tuple(r["key"]):r for r in pack.template_placement["rows"]}
    old=exact(pack.archive.read("npc-graphics-report.json"),GRAPHICS_BYTES,GRAPHICS_SHA)
    pairs={}
    for report,field in ((old,"rows"),(pack.generation_graphics,"pairs"),(pack.template_graphics,"pairs")):
        for r in report[field]:
            k=(r["graphic"],r["direction"])
            if k in pairs:require((r["status"],r["material"])==(pairs[k]["status"],pairs[k]["material"]),"exact existing material")
            pairs[k]=r
    ix=read(next(iter(PINS)));source=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    stack=facade.coordinator.stack;registry=RuntimeDynamicOccupancyRegistry()
    stack.npc_initial_occupancy.populate_registry(registry)
    existing=tuple(facade.initial_reference_objects)+tuple(roles.values())+tuple(generation_new.values())
    for obj in existing:
        require(obj.object_id not in registry.objects,"no duplicate baseline identity")
        registry.upsert(obj)
    require(len(registry.objects)==4271 and all(registry.objects.get(o.object_id)==o for o in (*villages.values(),*generation_reused.values(),*template_reused.values())),"exact current baseline")
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in existing)}
    known={tuple(r["key"]) for r in pack.rows}|set(roles)|set(villages)|set(generation_rows)|set(template_rows)
    npc=Path(npc).resolve();rows={};new={}
    profile=SimpleNamespace(rule_for_functionset=policy)
    for key,accepted in {**a,**b}.items():
        is_template=key in a
        p=placements[key] if is_template else transport[key]
        role=p["template_token"] if is_template else p["role"]
        require(accepted["status"]=="QUALIFIED_TEMPORARY_ADDITION" and key not in known and
                p["occupancy_status"]=="GEOMETRY_CLEAR_ROLE_PENDING" and not p["other_source_keys"] and not p["exact_seed_reuse_candidate"]
                and p["qualified_neighbor_count"]>0,"exact accepted placement")
        ref,ordinal=key;s=source[key];f=files[ref];owner=owner_path(npc,ref);raw=owner.read_bytes()
        sha=p["block_sha256"] if is_template else transport_src[key]["block_sha256"]
        require((len(raw),digest(raw))==(f[1],f[2]) and digest(raw[s[2]:s[3]])==s[4]==sha
                and (s[5],s[6],s[10])==(p["floor"],p["graphic"],p["direction"]),"exact original source and appearance")
        shape=source_shape(list(iter_blocks(owner))[ordinal])
        require(shape["template_token"]==s[11].lower() and not shape["direct_callback_keys"],"exact source template")
        if is_template:require(all(p[k]==v for k,v in shape.items()),"exact template shape")
        else:require(transport_src[key]["role"]==role and shape["argument_shape"]=="FILE" and transport_src[key]["birth_rect"]==p["point"]*2,"exact transport source shape")
        v=visual_row(dict(p,role=role,graphic_status="PAIR_REUSABLE_STRICT"),pairs[(p["graphic"],p["direction"])],pack.images)
        status,obj=qualification(v,facade.coordinator.topology,registry,stack.collision_router,reserved,profile)
        require(status=="QUALIFIED_TEMPORARY_ADDITION" and obj is not None and obj.overable and obj.object_id not in registry.objects,"recheck accepted placement")
        reserved.add(obj.position);registry.upsert(obj);rows[key]=v;new[key]=obj
    require(len(rows)==len(new)==41 and Counter(v["role"] for v in rows.values())==ROLES and len(registry.objects)==4312,"exact additive reference scope")
    return rows,new,dict(added_visual_references=41,template_additions=29,transport_additions=12,
                         new_reference_objects=41,collision_policy="SOURCE_BACKED_SINGLEPLAYER_REFERENCE",
                         native_overability_verified=False,complete_movement_executed=False,
                         new_interactions=0,quest_unlocked=False)
