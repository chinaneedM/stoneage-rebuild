"""Isolated shared-appearance candidates for four unresolved WarpMan cells.

Neither source is selected as canonical. A synthetic, noninteractive visual
key is valid only while all exact existing source occupants remain present.
No entity creation, removal from production, transport or precedence claim.
"""
from collections import Counter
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

class GroupGate:
    def __init__(self,old,registry,groups):
        self.old=old;self.registry=registry;self.groups=groups
    def allows(self,key):
        if key not in self.groups:return self.old.allows(key)
        p,expected=self.groups[key]
        return exact_occupants(self.registry.query(p).objects,expected)

def smoke(facade,pack,npc,server,canvas,size):
    if pack.generation_graphics is None:
        return dict(candidate_cells=0,private_graphics_available=False,new_runtime_admissions=0)
    report=run(npc)
    require(report["disposition_counts"]=={"DIFFERENT_PARAMETER_BYTES":4,"DIFFERENT_ROLE":1},"accepted overlap comparison")
    manifest=facade.coordinator.stack.npc_initial_occupancy
    joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
    registry=facade.coordinator.occupancy_registry;before=dict(registry.objects)
    old_gate=pack.live_gate
    old_floors={k:list(v) for k,v in pack.by_floor.items()}
    old_keys={tuple(r["key"]) for r in pack.rows}
    pairs={(r["graphic"],r["direction"]):r for r in pack.generation_graphics["pairs"]}
    candidates=[];counts=Counter();results=[];removed=0
    groups={}
    try:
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
            require(not set(keys)&old_keys,"no preexisting drawn source")
            p=MapPosition(*cell)
            pair=pairs[(g,d)]
            require(pair["material"] is not None and pair["status"] in ("STATIC_STRICT","SPR_ACTION_0_STRICT"),"exact same carrier material")
            key=("overlap-appearance-reference/"+str(cell[0]),0)
            v=visual_row(dict(key=key,floor=cell[0],point=list(cell[1:]),graphic=g,direction=d,
                              role="WarpMan",graphic_status="PAIR_REUSABLE_STRICT"),pair,pack.images)
            v["source_alternatives"]=keys
            require(key not in old_keys and all(key not in getattr(pack,n,{}) for n in ("texts","shops","exchanges","warps","enemies","services")),"noninteractive group identity")
            seeds=[joins[k] for k in keys if k in joins and joins[k].spawn_integrity_eligible]
            expected=tuple(expected_object(s) for s in seeds)
            require(all(s.position==p and s.functionset=="WarpMan" for s in seeds),"exact group source occupancy")
            existing=registry.query(p).objects
            if not facade.coordinator.topology.is_valid_position(p):status="OUTSIDE_TOPOLOGY"
            elif not exact_occupants(existing,expected):status="NO_EXACT_SOURCE_OCCUPANCY"
            elif any(row["x"]==p.x and row["y"]==p.y and pack.source_present(row["key"]) for row in pack.by_floor.get(p.floor_id,())):status="OTHER_VISUAL_PRESENT"
            else:
                status="QUALIFIED_SHARED_APPEARANCE"
                groups[key]=(p,expected);candidates.append((key,v,p,expected))
            counts[status]+=1
            results.append(dict(cell=list(cell),source_keys=keys,existing_source_occupants=len(expected),
                                actual_cell_occupants=len(existing),status=status))
        require(len(results)==4,"exact shared appearance scope")
        pack.live_gate=GroupGate(old_gate,registry,groups)
        for key,v,p,expected in candidates:
            pack.by_floor[p.floor_id].append(v)
            canvas.delete("all")
            require(pack.draw(canvas,p,(p.x,p.y,p.x,p.y),size)==[key],"one actual grouped Tk image")
            items=canvas.find_withtag("npc_original_visual_reference")
            require(len(items)==1 and set(canvas.gettags(items[0]))<={"npc_original_visual_reference","npc_original_animation_preview"},"no function or dialogue tag")
            for obj in expected:
                registry.remove(obj.object_id)
                try:
                    canvas.delete("all")
                    require(not pack.source_present(key) and not pack.draw(canvas,p,(p.x,p.y,p.x,p.y),size),"missing source must suppress shared appearance")
                finally:registry.upsert(obj)
                removed+=1
            require(pack.source_present(key),"exact restored group presence")
    finally:
        pack.live_gate=old_gate
        pack.by_floor.clear();pack.by_floor.update(old_floors)
        canvas.delete("all")
        require(registry.objects==before,"unchanged formal occupancy")
    return dict(candidate_cells=4,private_graphics_available=True,shared_tk_visuals=len(candidates),
                removed_source_rejections=removed,dispositions=dict(counts),rows=results,
                both_argument_alternatives_retained=True,different_role_cell_held=True,
                native_precedence_verified=False,new_runtime_admissions=0,new_interactions=0,
                quest_unlocked=False,combat_enabled=False)
