"""Read-only priority WarpMan source preflight; never activate a world edge."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_transport_usage_probe import assigned_file, iter_blocks, merge_file
from tools.stoneage_versioned_world_geometry_probe import _rect_from_fields
from tools.stoneage_shadowed_branch_fresh_start_dialogue_warp_bridge_probe import WARPMAN, _collect_dialogue_warps, _parse_points
from tools.stoneage_shadowed_branch_warpman_satisfiability_probe import _configured_maxlevel, _compare, parse_free_predicates
from tools.stoneage_materializable_world_topology import load_materializable_runtime_topology
from tools.stoneage_singleplayer_domain import MapPosition

ROOT=Path(__file__).resolve().parents[1]
INDEX=ROOT/"research/recovered/STONEAGE-MAP-WORLD-CONDITIONAL-INGRESS-CANDIDATES-R1.json"

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def key_fields(data):
    out={}
    for part in data.split(b"|"):
        if b":" not in part:
            if part.strip():
                out.setdefault(b"<unrecognized>",[]).append(part)
            continue
        k,v=part.split(b":",1)
        out.setdefault(k.strip().lower(),[]).append(v.strip())
    return out

def screen_plain(data, expected, maxlevel):
    """Use strict syntax plus existing parser; unknown money/actions stay blocked."""
    fields=key_fields(data)
    free=fields.get(b"free",[])
    warp=fields.get(b"warp",[])
    result=dict(free_count=len(free),warp_count=len(warp),
                money_field_present=b"money" in fields,
                level_domain_checked=False,level_one_predicate_only=None,
                allowed_level_count=None,ready_for_level_only_gate_replay=False)
    if len(free)!=1 or len(warp)!=1 or _parse_points(warp[0])!=(expected,):
        return {**result,"status":"AMBIGUOUS_OR_MISSING_FIELDS"}
    if not free[0]:
        return {**result,"status":"EMPTY_FREE_NOT_UNCONDITIONAL"}
    # The historical parser accepts numeric prefixes. A new level-only
    # contract cannot inherit that looseness without separate evidence.
    if re.fullmatch(rb"LV\s*(?:=|<|>)\s*[+-]?[0-9]+",free[0],re.I) is None:
        return {**result,"status":"UNSUPPORTED_FREE_SYNTAX"}
    clauses=parse_free_predicates(free[0])
    if len(clauses)!=1 or len(clauses[0])!=1 or clauses[0][0] is None or clauses[0][0].key!="LV":
        return {**result,"status":"UNSUPPORTED_FREE_SYNTAX"}
    atom=clauses[0][0]
    allowed=sum(_compare(v,atom.operator,atom.operand) for v in range(1,maxlevel+1))
    result.update(level_domain_checked=True,level_one_predicate_only=_compare(1,atom.operator,atom.operand),
                  allowed_level_count=allowed)
    if b"money" in fields:
        return {**result,"status":"MONEY_SEMANTICS_UNRESOLVED"}
    if set(fields)-{b"free",b"warp",b"nomal_msg",b"warp_msg"} or any(len(v)!=1 for v in fields.values()):
        return {**result,"status":"OTHER_SOURCE_FIELDS_UNRESOLVED"}
    return {**result,"status":"PURE_LEVEL_GATE_CANDIDATE" if allowed else "NO_LEVEL_DOMAIN_WITNESS",
            "ready_for_level_only_gate_replay":bool(allowed)}

def audit(npc_dir, setup):
    require(npc_dir.is_dir(),"NPC source directory missing")
    data=INDEX.read_bytes()
    index=json.loads(data)
    rows=[r for r in index["rows"] if set(r["condition_keywords"]) in (set(),{"LV"})]
    require(len(rows)==11 and sum(bool(r["condition_keywords"]) for r in rows)==9,
            "priority candidate inventory drift")
    topology=load_materializable_runtime_topology().topology
    maxlevel=_configured_maxlevel(setup)
    edges,_,_,_=_collect_dialogue_warps(npc_dir)
    checked=[]
    for row in rows:
        script=npc_dir/row["script_path"]
        create=npc_dir/row["create_path"]
        require(sha256(script.read_bytes()).hexdigest()==row["script_sha256"],"script source identity")
        require(sha256(create.read_bytes()).hexdigest()==row["create_sha256"],"create source identity")
        target=(row["target_floor"],*row["target_xy"])
        item=dict(source_floor=row["source_floor"],target=list(target),script_sha256=row["script_sha256"],
                  create_sha256=row["create_sha256"],source_hashes_verified=True,
                  ordinal_verified=False,coordinate_bounds_verified=False,collector_match_count=0)
        blocks=list(iter_blocks(create))
        ordinal=row["create_ordinal"]
        if not 0<=ordinal<len(blocks):
            checked.append({**item,"status":"CREATE_ORDINAL_UNRESOLVED"})
            continue
        block=blocks[ordinal]
        fields={k:v for k,v in block if k!=b"enemy"}
        refs=[]
        for k,v in block:
            if k==b"enemy":
                _,sep,arg=v.partition(b"|")
                if sep and assigned_file(arg)==row["script_path"]:
                    refs.append(v)
        if len(refs)!=1 or fields.get(b"floorid")!=str(row["source_floor"]).encode():
            checked.append({**item,"status":"CREATE_ORDINAL_UNRESOLVED"})
            continue
        item["ordinal_verified"]=True
        rect=_rect_from_fields(fields,center_key=b"borncenter",corner_key=b"borncorner")
        if rect is None:
            checked.append({**item,"status":"SOURCE_RECT_UNRESOLVED"})
            continue
        item["source_rect"]=list(rect)
        x1,y1,x2,y2=rect
        item["coordinate_bounds_verified"]=all(topology.is_valid_position(MapPosition(*p)) for p in (
            (row["source_floor"],x1,y1),(row["source_floor"],x2,y2),target))
        merged=merge_file(script)
        matches=[e for e in edges if e.kind==WARPMAN and e.source_floor==row["source_floor"] and
                 e.source_rect==rect and (e.destination_floor,e.destination_x,e.destination_y)==target and
                 e.argument_data==merged]
        item["collector_match_count"]=len(matches)
        if not item["coordinate_bounds_verified"] or len(matches)!=1:
            checked.append({**item,"status":"SPATIAL_OR_COLLECTOR_UNRESOLVED"})
            continue
        checked.append({**item,**screen_plain(merged,target,maxlevel)})
    return dict(schema="stoneage.map-world.priority-warpman-source-preflight.r1",
                index_sha256=sha256(data).hexdigest(),maxlevel_domain=maxlevel,rows=checked,
                active_edges_added=0,runtime_interaction_verified=False,
                native_execution_verified=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--npc-dir",type=Path,required=True)
    p.add_argument("--setup",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.npc_dir,a.setup),sort_keys=True))

if __name__=="__main__":main()
