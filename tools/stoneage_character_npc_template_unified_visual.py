"""Optional source-pinned rendering of 86 accepted existing template seeds.
Preserve existing collision attributes; no new occupancy or interactions.
"""
from pathlib import Path
from tools.stoneage_character_npc_world_census import read,PINS,indexed,require
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_character_npc_template_seed_visual import candidate_status
from tools.stoneage_singleplayer_domain import MapPosition

def prepare(facade,pack,npc,roles,villages,generation_rows,generation_new,generation_reused):
    report=getattr(pack,"template_graphics",None)
    if report is None:return {},{},dict(added_visual_references=0,private_extension_present=False,quest_unlocked=False)
    proof=pack.template_placement;result=proof["seed_visual_candidate"]
    require(result["candidate_visuals"]==result["removed_source_rejections"]==result["changed_collision_rejections"]==86
            and result["new_occupancy_objects"]==0 and result["new_interactions"]==0 and not result["quest_unlocked"],
            "exact accepted seed visual result")
    placements={tuple(r["key"]):r for r in proof["rows"]}
    dispositions={tuple(r["key"]):r for r in result["rows"]}
    require(len(placements)==len(dispositions)==116 and len(pack.images)==1714,"exact template source extent")
    stack=facade.coordinator.stack;manifest=stack.npc_initial_occupancy
    registry=RuntimeDynamicOccupancyRegistry();manifest.populate_registry(registry)
    existing=tuple(facade.initial_reference_objects)+tuple(roles.values())+tuple(generation_new.values())
    for obj in existing:
        require(obj.object_id not in registry.objects,"duplicate existing occupancy")
        registry.upsert(obj)
    require(len(registry.objects)==4271 and all(registry.objects.get(o.object_id)==o for o in (*villages.values(),*generation_reused.values())),"exact expanded occupancy baseline")
    ix=read(next(iter(PINS)));source=indexed(ix["create_rows"])
    npc=Path(npc).resolve();joins=replay_source_keys(npc,npc.parent/"map",manifest,ix)
    known={tuple(r["key"]) for r in pack.rows}|set(generation_rows)|set(roles)|set(villages)
    used={s.object_id for s in pack.live_gate.seeds.values()}|{o.object_id for o in (*pack.live_gate.additions.values(),*roles.values(),*villages.values(),*generation_new.values(),*generation_reused.values())}
    pairs={(r["graphic"],r["direction"]):r for r in report["pairs"]}
    rows={};reused={}
    for raw in report["rows"]:
        key=tuple(raw["key"]);p=placements[key];s=source[key]
        status=candidate_status(p)
        require(dispositions[key]==dict(key=list(key),template_token=p["template_token"],name_status=p["name_status"],status=status)
                and key not in known and s[4]==p["block_sha256"]==raw["block_sha256"] and
                (s[5],s[6],s[10])==(p["floor"],p["graphic"],p["direction"]),"exact accepted visual disposition")
        if status!="EXACT_SEED_VISUAL_CANDIDATE":continue
        seed=joins[key];obj=expected_object(seed);pos=MapPosition(p["floor"],*p["point"])
        require(seed.spawn_integrity_eligible and obj.position==pos and registry.query(pos).objects==(obj,)
                and obj.object_id not in used,"exact existing seed unchanged")
        used.add(obj.object_id)
        rows[key]=visual_row(dict(p,graphic_status="PAIR_REUSABLE_STRICT",role=p["template_token"]),pairs[(p["graphic"],p["direction"])],pack.images)
        reused[key]=obj
    require(len(rows)==len(reused)==86,"exact existing template visuals")
    return rows,reused,dict(added_visual_references=86,private_extension_present=True,
                            reused_existing_entities=86,new_reference_objects=0,nameless_visuals=27,
                            new_interactions=0,native_overability_verified=False,quest_unlocked=False)
