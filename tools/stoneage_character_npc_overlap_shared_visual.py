"""Accepted shared-appearance references for four unresolved WarpMan cells.

Neither source is selected as canonical. A synthetic, noninteractive visual
key is valid only while all exact existing source occupants remain present.
No entity creation, removal from production, transport or precedence claim.
"""
from tools.stoneage_character_npc_world_census import require,read,PINS
from tools.stoneage_character_npc_generation_overlap_source import run
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_singleplayer_domain import MapPosition

EXPECTED={
    (1014,14,20):(16018,7,"d5139cb534128f4c4eb5551cd0bd3d4660a09b54a81a48911440b8d68fcea69b"),
    (2014,16,16):(16092,4,"d9ad7e5f15a448238f9d7eec1339adee6cc8fbfb60525ab2f221d10d99d3f522"),
    (3014,16,16):(16092,4,"eda96a3d8ce3d02e6235edf2425746aa8ddec3ce64ac72fde8351abab64410a0"),
    (4014,19,16):(16018,7,"6ac7689410fa7af8ca75a1a25997217214fa32cb3861f00ccb90ec98c3c8298e"),
}
COMMON="384a091daf45e800a4e2e29b296eb0d327e85218bb6a4952dbc5f98501e4469a"

def exact_occupants(actual,expected):
    a={o.object_id:o for o in actual};b={o.object_id:o for o in expected}
    return bool(b) and len(a)==len(actual) and len(b)==len(expected) and a==b

def prepare(facade,pack,npc,final_rows,initial_objects,admitted_keys):
    """No current registry mutation; return synthetic rows and both source occupants."""
    if pack.generation_graphics is None:return {},{}
    from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
    from pathlib import Path
    report=run(npc)
    require(report["disposition_counts"]=={"DIFFERENT_PARAMETER_BYTES":4,"DIFFERENT_ROLE":1},"accepted overlap comparison")
    manifest=facade.coordinator.stack.npc_initial_occupancy
    joins=replay_source_keys(npc,Path(npc).resolve().parent/"map",manifest,read(next(iter(PINS))))
    registry=RuntimeDynamicOccupancyRegistry();manifest.populate_registry(registry)
    for obj in initial_objects:
        require(obj.object_id not in registry.objects,"initial reference duplicates baseline")
        registry.upsert(obj)
    old_keys={tuple(r["key"]) for r in final_rows}
    cells={(r["floor"],r["x"],r["y"]) for r in final_rows if tuple(r["key"]) in admitted_keys}
    pairs={(r["graphic"],r["direction"]):r for r in pack.generation_graphics["pairs"]}
    rows={};groups={}
    for item in report["rows"]:
        cell=tuple(item["cell"])
        if cell not in EXPECTED:
            require(cell==(122,162,12) and item["disposition"]=="DIFFERENT_ROLE","different-role cell remains held")
            continue
        g,d,arg=EXPECTED[cell];a,b=item["sources"]
        require(item["comparison"]["different_fields"]==["enemy"] and
                all((r["graphic"],r["direction"],r["role"])==(g,d,"WarpMan") for r in (a,b)) and
                a["template_variants"]==b["template_variants"] and
                [r["arguments"][0]["sha256"] for r in (a,b)]==[COMMON,arg],"exact shared appearance and distinct argument identities")
        keys=tuple(tuple(r["key"]) for r in (a,b))
        require(not set(keys)&old_keys and cell not in cells,"no competing admitted image")
        p=MapPosition(*cell);pair=pairs[(g,d)]
        require(pair["material"] is not None and pair["status"] in ("STATIC_STRICT","SPR_ACTION_0_STRICT"),"exact same carrier material")
        key=("overlap-appearance-reference/"+str(cell[0]),0)
        v=visual_row(dict(key=key,floor=cell[0],point=list(cell[1:]),graphic=g,direction=d,
                          role="WarpMan",graphic_status="PAIR_REUSABLE_STRICT"),pair,pack.images)
        v["source_alternatives"]=keys
        require(key not in old_keys and key not in rows,"disjoint shared visual identity")
        seeds=[joins[k] for k in keys]
        require(len(seeds)==2 and all(s.spawn_integrity_eligible and s.position==p and s.functionset=="WarpMan" for s in seeds),"both exact original source occupants")
        expected=tuple(expected_object(s) for s in seeds)
        require(facade.coordinator.topology.is_valid_position(p) and exact_occupants(registry.query(p).objects,expected),
                "accepted exact two-source occupancy at startup")
        groups[key]=(p,expected);rows[key]=v
    require(len(rows)==len(groups)==4,"exact accepted shared visual scope")
    return rows,groups
