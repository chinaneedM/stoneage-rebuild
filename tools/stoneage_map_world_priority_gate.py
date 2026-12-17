"""Opt-in additive map-stage contracts, preserving historical bootstrap and saves."""
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_contract
from tools.stoneage_map_world_priority_warpman import audit,screen_plain
from tools.stoneage_shadowed_branch_fresh_start_dialogue_warp_bridge_probe import WARPMAN,_collect_dialogue_warps

IDS={(100,11101):"map_world_priority_100_11101",(20604,20605):"map_world_priority_20604_20605"}

def require(ok,why):
    if not ok:raise ValueError(why)

def extend_profile(profile):
    raw=dict(profile.raw)
    rows=list(raw["state_gated_transitions"])
    require(not set(IDS.values())&set(profile.transitions),"priority profile already extended")
    for (source,target),tid in IDS.items():
        rows.append(dict(id=tid,kind="WARPMAN",source_floor=source,destination_floor=target,
                         unconditional=False,source_profile="recovered25",
                         gate="DERIVED_RECOVERED25_FREE_PREDICATES",predicate_shape=["LV"],
                         source_scope="EXACT_PRIORITY_ORIGINAL_SCRIPT_CREATE"))
    raw["state_gated_transitions"]=rows
    result=load_runtime_bootstrap_contract(raw)
    require(result.contract_id==profile.contract_id and result.routes==profile.routes,
            "priority profile changes historical session identity")
    return result

def derive_priority_edges(profile,npc_dir,setup):
    enabled=set(profile.transitions)&set(IDS.values())
    if not enabled:return {}
    require(enabled==set(IDS.values()),"partial priority extension refused")
    report=audit(npc_dir,setup)
    ready=[r for r in report["rows"] if r.get("ready_for_level_only_gate_replay")]
    require({(r["source_floor"],r["target"][0]) for r in ready}==set(IDS) and len(ready)==2,
            "priority source audit scope drift")
    edges,_,_,_=_collect_dialogue_warps(npc_dir)
    result={}
    for row in ready:
        tid=IDS[(row["source_floor"],row["target"][0])]
        matches=[e for e in edges if e.kind==WARPMAN and e.source_floor==row["source_floor"]
                 and tuple(e.source_rect)==tuple(row["source_rect"])
                 and (e.destination_floor,e.destination_x,e.destination_y)==tuple(row["target"])]
        require(len(matches)==1,"priority dialogue edge not unique")
        edge=matches[0]
        require(screen_plain(edge.argument_data,tuple(row["target"]),report["maxlevel_domain"])
                ["ready_for_level_only_gate_replay"],"priority source gate drift")
        result[tid]=edge
    return result
