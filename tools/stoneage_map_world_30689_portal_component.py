"""Static conditional-landing portal graph for the original 30689 component.

The 30695 WarpMan condition is NOT satisfied or executed. Its original target
is a diagnostic anchor only. Never create a player, save or artificial entry.
A portal landing does not imply an automatic native retrigger: each modeled
transfer requires a subsequent local approach to a distinct portal source.
"""
import argparse
from collections import Counter,deque
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_classic_frontier_source_bindings import inspect as bindings
from tools.stoneage_map_world_1067_warpman_census import inspect as dialogue
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_dungeon103_component import STEPS
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_local_runtime_core import WorldRegionRequest

ROOT=Path(__file__).resolve().parents[1]
RECEIPT=ROOT/"research/recovered/STONEAGE-MAP-WORLD-CLASSIC-FRONTIER-SOURCE-BINDINGS-CI-20261220.json"
FLOOR=30689
ANCHOR=(12,34)
TARGETS={30691,30692}

def local_paths(w,h,start,portals,held,allowed):
    require(0<=start[0]<w and 0<=start[1]<h,"anchor bounds")
    seen={start:0};queue=deque([start]);hits={}
    while queue:
        p=queue.popleft()
        for dx,dy in STEPS:
            q=p[0]+dx,p[1]+dy
            if not(0<=q[0]<w and 0<=q[1]<h) or q in seen or q in held or not allowed(p,q):
                continue
            seen[q]=seen[p]+1
            if q in portals:hits[q]=seen[q]
            else:queue.append(q)
    return hits

def graph_routes(anchor,transfers,local):
    """Minimum modeled transfers, not shortest native movement."""
    seen={anchor};queue=deque([(anchor,[])])
    reached={}
    while queue:
        p,path=queue.popleft()
        for q,n in sorted(local[p].items()):
            target=transfers[q]
            next_path=path+[dict(from_xy=list(p),source_xy=list(q),destination=list(target),static_steps=n)]
            if target[0]!=FLOOR:
                reached.setdefault(target[0],next_path);continue
            xy=target[1:]
            if xy not in seen:
                seen.add(xy);queue.append((xy,next_path))
    return reached,seen

def inspect(stack,npc):
    receipt=json.loads(RECEIPT.read_bytes())
    require(receipt["job_id"]==155889739018 and receipt["checks_passed"]==5,"source binding receipt identity")
    source=bindings(stack,npc)
    require(json.loads(json.dumps(source,sort_keys=True))==receipt["result"],"accepted binding replay")
    rows=[r for r in source["rows"] if r["source"][0]==FLOOR]
    require(len(rows)==32 and Counter(r["status"] for r in rows)==
        {"SAME_FLOOR_REFERENCE":25,"ORDINARY_GEOMETRY_CANDIDATE":7},"component records")
    transfers={}
    for r in rows:
        f,x,y,x2,y2=r["source"]
        require((x,y)==(x2,y2) and not r["timed"] and len(r["source_bindings"])==1
                and r["source_bindings"][0]["path"]=="genout/kingwarp.create","unique original portal")
        require((x,y) not in transfers,"duplicate source")
        transfers[x,y]=tuple(r["destination"])
    require(Counter(t[0] for t in transfers.values())=={FLOOR:25,30691:4,30692:3},"target scope")
    dr=dialogue(stack,npc)["rows"]
    incoming=[r for r in dr if r["target"][0]==FLOOR and r["source_floor"]!=FLOOR]
    require(len(incoming)==1,"original external condition scope")
    gate=incoming[0]
    require(gate["source_floor"]==30695 and gate["script"]=="king/event69_26"
        and gate["target"]==[FLOOR,*ANCHOR] and gate["status"]=="PREDICATES_HELD"
        and gate["bounds_verified"] and gate["source_hashes_verified"],"qualified conditional target")
    topology=stack.world_adapter.topology
    m=topology.maps[FLOOR];w,h=m.width,m.height
    require(w*h<=65536,"bounded original component")
    def region(f):
        m=topology.maps[f]
        return stack.region_provider.materialize_region(WorldRegionRequest(f,0,0,m.width-1,m.height-1,"recovered25")).payload
    raw=region(FLOOR);require(raw.event_ids is not None,"client event plane required")
    held={(e.source.x,e.source.y) for e in topology.legacy_warps if e.active and e.source.floor_id==FLOOR}
    require(not held.intersection(transfers),"existing portal precedence unresolved")
    starts={ANCHOR}|{t[1:] for t in transfers.values() if t[0]==FLOOR}
    cache={}
    def allowed(p,q):
        k=p,q
        if k not in cache:
            cache[k]=stack.collision_router.routed_step_verdict(
                origin=MapPosition(FLOOR,*p),destination=MapPosition(FLOOR,*q)).decision.allowed
        return cache[k]
    local={p:local_paths(w,h,p,set(transfers),held,allowed) for p in sorted(starts)}
    routes,reached=graph_routes(ANCHOR,transfers,local)
    terminals=[]
    for f in sorted(TARGETS):
        p=region(f);require(p.event_ids is None,"server-only target event plane absent")
        targets=sorted({t[1:] for t in transfers.values() if t[0]==f})
        for x,y in targets:
            require(topology.is_valid_position(MapPosition(f,x,y)),"terminal original coordinate")
            terminals.append(dict(floor=f,landing=[x,y],geometry=[p.map_width,p.map_height],
                original_payload_sha256=p.payload_sha256,event_plane_absent=True,
                conditional_static_route=routes.get(f)))
    return dict(schema="stoneage.map-world.30689-portal-component.r1",floor=FLOOR,
        geometry=[w,h],original_payload_sha256=raw.payload_sha256,original_portals=32,
        same_floor_portals=25,external_portals=7,
        source_event_low_counts=dict(Counter(raw.event_ids[y*w+x]&0xfff for x,y in transfers)),
        conditional_gate=gate,condition_evaluated=False,conditional_anchor=list(ANCHOR),
        held_existing_portals=len(held),local_anchor_count=len(local),
        local_approach_count=sum(map(len,local.values())),reachable_diagnostic_anchors=len(reached),
        local_approaches=[dict(anchor=list(p),portals=[dict(xy=list(q),static_steps=n)
            for q,n in sorted(hits.items())]) for p,hits in sorted(local.items())],
        reachable_terminal_floors=sorted(routes),terminal_rows=terminals,
        directed_step_verdicts=len(cache),static_only=True,actual_arrivals=[],new_active_edges=0,
        native_landing_precedence_verified=False,player_sessions_created=0,saves_written=0,
        production_topology_changed=False)

def run(bundle,client,npc,server,setup,mapset,adrn):
    return stack_run(bundle,client,npc,server,setup,mapset,adrn,include_five=True,
        include_server=True,include_residual_server=True,include_residual_client=True,
        owner_direct=True,inspect_stack=lambda stack:inspect(stack,npc))["runtime_viewport"]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn),sort_keys=True))
