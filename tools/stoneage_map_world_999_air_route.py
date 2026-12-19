"""Verify five original Airplane route sequences and floor999 transit layouts.

Exact route points and descendant transport-state reference only. Never
manufacture a player session, walk route, intermediate stop or disembarkation.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_regional_transport_frontier import TRANSIT,pinned_json
from tools.stoneage_map_world_airplane_approach import CREATE,exact_field,route_points
from tools.stoneage_transport_usage_probe import iter_blocks,merge_file,assigned_file
from tools.stoneage_versioned_world_geometry_probe import _template_functionsets,_rect_from_fields
from tools.stoneage_transport_core_model import (init_state,depart,reach_current_target,
    finish_terminal,air_set_point_effect,wait_departure_ready)
from tools.stoneage_local_runtime_core import WorldRegionRequest
from tools.stoneage_singleplayer_domain import MapPosition

CREATE_SHA="1083c890f2cb8a0218ae5c0d2e05533b3f4ee5660c264889ba8a8ac6068f92bf"


def reference_sequence(points,wait,oneway):
    require(len(points)>=2,"route point count")
    state=init_state(kind="air",route_count=1,selected_route=1,
        selected_route_points=len(points),now=0,waittime=wait,oneway=oneway)
    require(not wait_departure_ready(state,wait) and wait_departure_ready(state,wait+1),"wait boundary")
    state=depart(state)["state"]
    current=points[0][0];changes=[];indices=[]
    while True:
        i=state.routepoint
        require(2<=i<=len(points),"route index")
        p=points[i-1]
        effect=air_set_point_effect(current_floor=current,point=p,passenger_count=1)
        if p[0]!=current:
            require(effect["vehicle_warp"]==p and effect["passengers_warped"]==1,"cross-map effect")
            changes.append(dict(from_floor=current,target=list(p),route_index=i))
        else:
            require(effect["vehicle_warp"] is None and effect["passengers_warped"]==0,"same-floor effect")
        current=p[0];indices.append(i)
        step=reach_current_target(state,len(points),now=1000)
        state=step["state"]
        if step["terminal"]:break
    require(indices==list(range(2,len(points)+1)) and current==points[-1][0],"terminal sequence")
    require(not finish_terminal(state,now=1003,new_route=1,new_route_points=len(points))["changed"],
            "turnaround early")
    turn=finish_terminal(state,now=1004,new_route=1,new_route_points=len(points))
    require(turn["changed"] and turn["discharge_whole_transport_party"]
            and turn["state"].routepoint==len(points)-1,"terminal reference")
    return dict(forward_indices=indices,cross_floor_effects=changes,terminal=list(points[-1]),
                terminal_discharge_reference=True,reverse_mode=turn["state"].mode,
                reverse_waiting=turn["state"].mode==0,original_native_execution=False)


def inspect(stack,npc):
    pins={r["source_parameter_path"]:r for r in pinned_json(TRANSIT)["original_parameter_source_receipts"]
          if (r.get("original_derived_numeric") or {}).get("source_type")=="airplane"}
    require(len(pins)==5,"airplane scope")
    p=npc/CREATE
    require(sha256(p.read_bytes()).hexdigest()==CREATE_SHA,"original CREATE identity")
    blocks=list(iter_blocks(p))
    funcs=_template_functionsets(npc)
    topology=stack.world_adapter.topology
    rows=[];seen=set();transit_points=set()
    for ordinal,block in enumerate(blocks):
        fields=dict(block)
        for k,v in block:
            if k!=b"enemy":continue
            name,sep,arg=v.partition(b"|")
            if not sep or funcs.get(name.strip().lower())!=b"airplane":continue
            path=assigned_file(arg)
            require(path in pins and path not in seen,"exact airplane source reference")
            seen.add(path)
            pin=pins[path];d=pin["original_derived_numeric"]
            f=npc/path
            require(sha256(f.read_bytes()).hexdigest()==pin["source_member_sha256"],"original argument identity")
            raw=merge_file(f)
            route=route_points(exact_field(raw,b"routeto1"))
            require(len(route)==d["original_routeto_count"]
                    and list(route[0])==d["first_route_word_tuple"]
                    and list(route[-1])==d["last_route_word_tuple"],"route identity")
            require(int(fields[b"floorid"])==route[0][0],"source placement floor")
            rect=_rect_from_fields(fields,center_key=b"borncenter",corner_key=b"borncorner")
            require(rect is not None and rect[0]<=route[0][1]<=rect[2] and rect[1]<=route[0][2]<=rect[3],
                    "original boarding rectangle")
            controls={k:int(exact_field(raw,k.encode())) for k in ("routenum","waittime","needstone","oneway")}
            require(controls=={"routenum":d["original_routenum_literal"],
                              "waittime":d["original_waittime_literal"],
                              "needstone":d["original_needstone_literal"],
                              "oneway":d["original_oneway_literal"]},"original control identity")
            points=[]
            for i,point in enumerate(route):
                q=MapPosition(*point)
                require(topology.is_valid_position(q),"original route point outside candidate layout")
                region=stack.region_provider.materialize_region(WorldRegionRequest(floor_id=q.floor_id,
                    x1=q.x,y1=q.y,x2=q.x,y2=q.y,world_profile="recovered25")).payload
                points.append(dict(index=i+1,point=list(point),source_kind=region.source_kind,
                    original_payload_sha256=region.payload_sha256,
                    event_plane_absent=region.event_ids is None,terminal=i==len(route)-1))
                if q.floor_id==999:
                    require(0<i<len(route)-1,"999 is not an original terminal or boarding source")
                    transit_points.add(point)
            rows.append(dict(script=path,create_ordinal=ordinal,argument_sha256=pin["source_member_sha256"],
                controls=controls,points=points,reference=reference_sequence(route,controls["waittime"],controls["oneway"])))
    require(seen==pins.keys() and len(rows)==5 and all(any(x["point"][0]==999 for x in row["points"]) for row in rows),
            "complete five-route transit membership")
    return dict(schema="stoneage.map-world.999-air-route-reference.r1",route_count=len(rows),
        original_route_point_count=sum(len(r["points"]) for r in rows),
        distinct_999_transit_points=len(transit_points),all_points_original_layout_verified=True,
        ordinary_999_ingress=False,original_999_terminal_count=0,rows=rows,
        descendant_state_reference_only=True,native_vehicle_movement_verified=False,
        actual_passenger_arrivals=[],desktop_transport_activated=False,
        new_active_edges=0,production_topology_changed=False)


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
