"""Original 5107/30607 portal boundary and destination continuation audit.

Inspect all classic records incident to these four floors, not just the three
expansion records. Trace directed collision approaches and original landing
event values. Landing on a portal is reported, not automatically retriggered.
No player relocation, conditional activation, new edge or save.
"""
import argparse
from collections import defaultdict,deque
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_classic_frontier_source_bindings import inspect as bind
from tools.stoneage_map_world_30689_portal_component import local_paths
from tools.stoneage_versioned_world_geometry_probe import _parse_create_geometry
from tools.stoneage_map_world_1067_warp_census import signature
from tools.stoneage_map_world_dungeon103_component import STEPS
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_local_runtime_core import WorldRegionRequest

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
RECEIPT=ROOT/"STONEAGE-MAP-WORLD-CLASSIC-FRONTIER-SOURCE-BINDINGS-CI-20261220.json"
BLOB="e874e64b0cdd2c0b06838829ad666a242afb9727"
TRANSPORT=ROOT/"STONEAGE-MAP-WORLD-ALL-SOURCE-TRANSPORT-CI-20261220.json"
TRANSPORT_BLOB="e6f659b31844d7538f91ed0b347bc29264be680b"
SOURCES={5107,30607}
FLOORS={5107,5106,30607,30604}
EXPECTED={(5107,0,6):(5106,26,4),(5107,0,7):(5106,26,4),
          (30607,7,24):(30604,20,53)}

def point(p):
    return (p.floor_id,p.x,p.y)

def closure(graph,starts):
    seen=set(starts);queue=deque(sorted(seen))
    while queue:
        p=queue.popleft()
        for q in sorted(graph.get(p,())):
            if q not in seen:seen.add(q);queue.append(q)
    return seen

def inspect(stack,npc):
    receipt=json.loads(pinned(RECEIPT,BLOB))
    source=bind(stack,npc)
    require(receipt["job_id"]==155889739018 and receipt["checks_passed"]==5 and
            json.loads(json.dumps(source,sort_keys=True))==receipt["result"],"source binding replay")
    selected=[r for r in source["rows"] if r["source"][0] in SOURCES]
    require(len(selected)==3 and {tuple(r["source"][:3]):tuple(r["destination"]) for r in selected}==EXPECTED
        and all(r["status"]=="ORDINARY_GEOMETRY_CANDIDATE" and not r["timed"] for r in selected),"exact three candidates")
    topology=stack.world_adapter.topology
    _,raw=_parse_create_geometry(npc,set(topology.maps))
    all_records=[signature(r) for r in raw]
    require(len(all_records)==2904,"full classic scope")
    incident=[r for r in all_records if r[0] in FLOORS or r[5] in FLOORS]
    transport=json.loads(pinned(TRANSPORT,TRANSPORT_BLOB))["result"]
    nonclassic=[r for r in transport["nonclassic_rows"] if r["source_floor"] in FLOORS or r["target"][0] in FLOORS]
    active=[e for e in topology.legacy_warps if e.active]
    ordinary_graph=defaultdict(set)
    for e in active:
        if e.time_token is None:ordinary_graph[e.source.floor_id].add(e.destination.floor_id)
    # Four real birth floor IDs are the accepted ordinary-start anchors.
    births={100,200,300,400}
    require(births<=topology.maps.keys(),"birth floor scope")
    before=closure(ordinary_graph,births)
    graph={f:set(v) for f,v in ordinary_graph.items()}
    for s,t in EXPECTED.items():graph.setdefault(s[0],set()).add(t[0])
    after=closure(graph,births)
    full={}
    for f in sorted(FLOORS):
        m=topology.maps[f]
        require(m.width*m.height<=65536,"bounded original payload")
        full[f]=stack.region_provider.materialize_region(WorldRegionRequest(f,0,0,m.width-1,m.height-1,"recovered25")).payload
    def event(p):
        f,x,y=p;v=full[f]
        require(0<=x<v.map_width and 0<=y<v.map_height,"original endpoint bounds")
        return None if v.event_ids is None else v.event_ids[y*v.map_width+x]&0xfff
    def allowed(f,p,q):
        return stack.collision_router.routed_step_verdict(origin=MapPosition(f,*p),
            destination=MapPosition(f,*q)).decision.allowed
    rows=[]
    for s,t in sorted(EXPECTED.items()):
        f,x,y=s;p=full[f]
        approaches=[]
        for dx,dy in STEPS:
            q=x+dx,y+dy
            if 0<=q[0]<p.map_width and 0<=q[1]<p.map_height and allowed(f,q,(x,y)):
                approaches.append(list(q))
        row=next(r for r in selected if tuple(r["source"][:3])==s)
        require(len(approaches)==row["static_allowed_approaches"],"original approach census drift")
        landing=topology.active_warp_at(MapPosition(*t))
        overlap=[list(r) for r in incident if r[0]==t[0] and r[1]<=t[1]<=r[3] and r[2]<=t[2]<=r[4]]
        rows.append(dict(source=list(s),target=list(t),original_source_binding=row["source_bindings"],
            source_event_low=event(s),target_event_low=event(t),source_kind=p.source_kind,
            target_kind=full[t[0]].source_kind,static_approaches=approaches,
            target_overlapping_original_records=overlap,
            target_active_warp_destination=None if landing is None else list(point(landing.destination)),
            source_in_birth_floor_graph=f in before))
    continuation=[]
    for f,x,y in sorted(set(EXPECTED.values())):
        p=full[f];portals=set();held=set()
        for a,x1,y1,x2,y2,df,tx,ty,timed in all_records:
            if a!=f:continue
            if not timed and (x1,y1)==(x2,y2) and 0<=x1<p.map_width and 0<=y1<p.map_height:
                portals.add((x1,y1))
            else:
                held.update((u,v) for u in range(max(0,x1),min(p.map_width-1,x2)+1)
                    for v in range(max(0,y1),min(p.map_height-1,y2)+1))
        for e in active:
            if e.source.floor_id==f:
                xy=(e.source.x,e.source.y)
                if e.time_token is None:portals.add(xy)
                else:held.add(xy)
        hits=local_paths(p.map_width,p.map_height,(x,y),portals,held,lambda a,b:allowed(f,a,b))
        continuation.append(dict(floor=f,landing=[x,y],landing_is_portal=(x,y) in portals or (x,y) in held,
            local_approaches=[dict(xy=list(q),static_steps=n) for q,n in sorted(hits.items())],
            held_cells=len(held),original_payload_sha256=p.payload_sha256))
    return dict(schema="stoneage.map-world.5107-30607-portal-boundaries.r1",rows=rows,
        original_classic_incident_records=[list(r) for r in incident],nonclassic_incident_records=nonclassic,
        terminal_continuations=continuation,ordinary_birth_graph_before=len(before),
        diagnostic_birth_graph_after=len(after),diagnostic_added_floor_ids=sorted(after-before),
        static_only=True,actual_arrivals=[],new_active_edges=0,native_landing_precedence_verified=False,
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
