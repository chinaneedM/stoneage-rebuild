"""Source-only WarpMan branch census on all 1067 isolated candidate floors.

Re-read actual preserved scripts and CREATE blocks; never dispatch dialogue,
debit currency, grant a flag/item or infer native precedence. A blank FREE
field is not a free passage. Count source branch records, not traversals.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json
from tools.stoneage_map_world_regional_overlap import matched_rectangles, overlaps
from tools.stoneage_versioned_world_geometry_probe import _template_functionsets
from tools.stoneage_transport_usage_probe import iter_blocks
from tools.stoneage_ordered_runtime_world_topology import load_ordered_materializable_runtime_topology
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_local_runtime_core import WorldRegionRequest

RETURN_TARGETS={
    "genout/wpm_40_1_8":(31401,92,27),
    "genout/wpm_40_13_1":(31301,10,104),
    "genout/wpm_40_12_18":(31501,32,2),
}


def classify_branch(source,target,segment):
    if 130 in (source,target[0]):
        return "UNRESOLVED_130_SERVER_VARIANTS"
    if segment["source_condition_keywords"]:
        return "PREDICATES_HELD"
    if "MONEY" in segment["source_key_occurrences"]:
        return "MONEY_DIALOGUE_HELD"
    return "OTHER_DIALOGUE_HELD"


def plain_fields(raw):
    fields={}
    for line in raw.splitlines():
        if not line.strip():
            continue
        key,sep,value=line.partition(b":")
        require(sep and key not in fields,"plain script field shape")
        fields[key]=value.strip()
    return fields


def verify_return_fee(raw,target):
    fields=plain_fields(raw)
    require(fields.get(b"FREE")==b"" and fields.get(b"MONEY")==b"300"
            and fields.get(b"WARP")==",".join(map(str,target)).encode(),
            "floor40 original paid return source")
    return dict(stone_fee=300,empty_free=True,
                source_keys=sorted(k.decode("ascii") for k in fields),
                confirmation_required_for_candidate=True)


def inspect(stack,npc):
    topology=stack.world_adapter.topology
    base=set(load_ordered_materializable_runtime_topology().topology.maps)
    added=set(topology.maps)-base
    require(len(base)==826 and len(added)==241 and len(topology.maps)==1067,"map scope")
    char=char_index()
    data=pinned_json(WARP)
    files={r[0]:r[2] for r in char["source_files"]}
    blocks={(r[0],r[1]):r for r in char["create_rows"]}
    functions=_template_functionsets(npc)
    segments=defaultdict(list)
    for s in data["source_control_segments"]:
        segments[s["script_path"]].append(s)
    rows=[]
    verified_files={}
    create_cache={}
    for ref in data["source_create_references"]:
        path,script=ref["source_create_path"],ref["original_source_script_path"]
        if path.startswith("my/") or script.startswith("my/"):
            continue
        related=[(s,tuple(t)) for s in segments[script] for t in s["source_warp_coordinate_triples"]
                 if ref["floor_id"] in added or t[0] in added]
        if not related:
            continue
        floor=ref["floor_id"];ordinal=ref["source_create_brace_ordinal"]
        record=blocks[path,ordinal]
        create=(npc/path).read_bytes()
        raw=(npc/script).read_bytes()
        require(sha256(create).hexdigest()==ref["source_create_sha256"]==files[path]
                and sha256(raw).hexdigest()==ref["original_source_script_sha256"]==files[script]
                and record[5]==floor and sha256(create[record[2]:record[3]]).hexdigest()==record[4]
                and [script,"EXACT_SAME_NPC_SUBTREE_PATH",files[script]] in record[15],
                "CREATE/script source identity")
        verified_files[path]=files[path];verified_files[script]=files[script]
        if path not in create_cache:
            create_cache[path]=list(iter_blocks(npc/path))
        matches=[rect for idx,rect in matched_rectangles(create_cache[path],functions,floor,script)
                 if idx==ordinal]
        rect=matches[0] if len(matches)==1 else None
        for s,target in related:
            require(s["original_file_sha256"]==files[script],"script branch identity")
            row=dict(source_floor=floor,source_rect=list(rect) if rect is not None else None,
                target=list(target),create=path,create_ordinal=ordinal,script=script,
                create_sha256=files[path],script_sha256=files[script],
                branch_ordinal=s["source_segment_ordinal"],header=s["source_header_marker"],
                condition_keywords=s["source_condition_keywords"],
                source_money=s["source_misc_numeric_fields"].get("MONEY"),
                status=classify_branch(floor,target,s),source_hashes_verified=True)
            row["bounds_verified"]=rect is not None and all(topology.is_valid_position(MapPosition(*v))
                for v in ((floor,*rect[:2]),(floor,*rect[2:]),target))
            row["ordinary_warp_overlaps"]=overlaps(topology.legacy_warps,floor,rect,list(target)) if rect else []
            if row["bounds_verified"]:
                p=MapPosition(*target)
                v=stack.region_provider.materialize_region(WorldRegionRequest(floor_id=p.floor_id,
                    x1=p.x,y1=p.y,x2=p.x,y2=p.y,world_profile="recovered25")).payload
                row["target_event_low"]=None if v.event_ids is None else v.event_ids[0]&0xfff
                row["target_source_kind"]=v.source_kind
            if script in RETURN_TARGETS:
                require(floor==40 and target==RETURN_TARGETS[script] and s["source_misc_numeric_fields"]["MONEY"]==300
                        and row["bounds_verified"],"floor40 paid return evidence")
                row["fixed_fee_source"]=verify_return_fee(raw,target)
            rows.append(row)
    require(len(rows)==19 and len([r for r in rows if "fixed_fee_source" in r])==3,"branch scope drift")
    incoming={r["target"][0] for r in rows if r["source_floor"] in base and r["target"][0] in added}
    require(incoming=={130,40,30689},"indexed incoming destinations drift")
    return dict(schema="stoneage.map-world.1067-warpman-source-census.r1",
        source_branch_records=len(rows),distinct_verified_source_files=len(verified_files),
        bounds_verified=sum(r["bounds_verified"] for r in rows),status_counts=dict(Counter(r["status"] for r in rows)),
        indexed_incoming_added_floor_ids=sorted(incoming),floor40_fixed_fee_return_count=3,rows=rows,
        predicates_evaluated=False,dialogue_dispatched=False,stone_debited=False,
        actual_arrivals=[],new_active_edges=0,production_topology_changed=False)


def run(bundle,client,npc,server,setup,mapset,adrn):
    result=stack_run(bundle,client,npc,server,setup,mapset,adrn,include_five=True,
        include_server=True,include_residual_server=True,include_residual_client=True,
        owner_direct=True,inspect_stack=lambda stack:inspect(stack,npc))
    return result["runtime_viewport"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn),sort_keys=True))
