"""Local-layout-qualified later route test only; no official topology changes.

Compare all available copies in the accepted receipt, check real reconstructed
collision, then use synthetic adjacent test seeds and temporary saves.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import tempfile
from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_reciprocal_local_layout_batch import load
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_eden_race_collision import neighbors
from tools.stoneage_map_world_later_reciprocal_runtime import nonportal_neighbors
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology,LegacyWarpEdge
from tools.stoneage_local_runtime_core import WorldRegionRequest
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-RECIPROCAL-LOCAL-LAYOUT-BATCH-CI-20261220.json"

def select():
    prior=json.loads(RECEIPT.read_bytes())
    require(prior["source_head"]=="a4e26ab7a5bd5078b502cfd561d9b15c4394dd4e"
            and prior["job_id"]==156277755652,"local receipt identity")
    warp,(records,points,floors)=load()
    result=prior["result"]
    require(set(result["selected_records"])=={r["line"] for r in records},"source scope")
    exact=set()
    for row in result["rows"]:
        copies=[{tuple(p["point"]) for p in c["endpoints"] if p["windows"]["8"]["exact"]}
                for c in row["candidates"]]
        require(copies,"missing copy")
        exact.update(set.intersection(*copies))
    held=points-exact
    require(held=={(708,71,51),(60009,21,3)},"held local differences")
    selected=[r for r in records if tuple(r["origin"]) in exact and tuple(r["destination"]) in exact]
    require(len(selected)==100 and {r["line"] for r in records}-{r["line"] for r in selected}
            =={1306,1307,1463,1464},"selected lines")
    endpoints={tuple(p) for r in selected for p in (r["origin"],r["destination"])}
    cells={p:warp["dat_points"][",".join(map(str,p))] for p in endpoints}
    return selected,cells

def inspect(stack):
    records,cells=select()
    old=stack.world_adapter.topology
    require(len(old.maps)==1067,"isolated scope")
    points={}
    for p,prior in sorted(cells.items()):
        f,x,y=p
        m=old.maps[f];pos=MapPosition(*p)
        require([m.width,m.height]==prior["geometry"] and old.active_warp_at(pos) is None,"geometry/active edge")
        payload=stack.region_provider.materialize_region(WorldRegionRequest(
            floor_id=f,x1=x,y1=y,x2=x,y2=y,world_profile="recovered25")).payload
        require(payload.payload_sha256==prior["dat_sha256"] and payload.event_ids is not None
                and payload.event_ids[0]==prior["event"],"endpoint DAT identity")
        steps=[]
        for nx,ny in neighbors(x,y,m.width,m.height):
            q=MapPosition(f,nx,ny)
            i=stack.collision_router.routed_step_verdict(origin=q,destination=pos).decision
            o=stack.collision_router.routed_step_verdict(origin=pos,destination=q).decision
            steps.append(dict(neighbor=[nx,ny],inward=bool(i.allowed),outward=bool(o.allowed)))
        points[p]=steps
    usable={p for p,ss in points.items() if any(s["inward"] for s in ss) and any(s["outward"] for s in ss)}
    admitted=[r for r in records if tuple(r["origin"]) in usable and tuple(r["destination"]) in usable]
    edges=tuple(LegacyWarpEdge(source=MapPosition(*r["origin"]),destination=MapPosition(*r["destination"]),
                              time_token=None,active=True) for r in admitted)
    topology=HistoricalWorldTopology.from_provenance_maps(old.maps,legacy_warps=old.legacy_warps+edges)
    adapter=stack.world_adapter;raw=dict(adapter.profile.raw);world=dict(raw["world"])
    world["active_classic_warp_count"]=len(topology.legacy_warps);raw["world"]=world
    profile=replace(adapter.profile,raw=raw)
    candidate=replace(adapter,profile=profile,runtime=replace(adapter.runtime,topology=topology))
    candidate._validate()
    isolated=replace(stack,profile=profile,world_adapter=candidate)
    reports=[]
    with tempfile.TemporaryDirectory(prefix="stoneage-local-reciprocal-test-only-") as tmp:
        def facade():
            return LocalApplicationFacade(LocalRuntimeSessionCoordinator(
                stack=isolated,persistence=LocalFilesystemPersistenceStore(Path(tmp))))
        for r in admitted:
            a,b=map(tuple,(r["origin"],r["destination"]));source,target=MapPosition(*a),MapPosition(*b)
            f=facade();seed=f.new_game(1)
            starts=nonportal_neighbors(topology,source,points[a],"inward")
            departures=nonportal_neighbors(topology,target,points[b],"outward")
            report=dict(line=r["line"],origin=a,destination=b,status="NO_ROUNDTRIP")
            for start in starts:
                session=replace(seed,player_position=start)
                first=f.move_one_cell(session,destination=source)
                if not(first.resolution.moved and first.resolution.warp_triggered and first.session.player_position==target):continue
                for q in departures:
                    off=f.move_one_cell(first.session,destination=q)
                    if not(off.resolution.moved and not off.resolution.warp_triggered and off.session.player_position==q):continue
                    back=f.move_one_cell(off.session,destination=target)
                    if not(back.resolution.moved and back.resolution.warp_triggered and back.session.player_position==source):continue
                    require(back.session.player_state==session.player_state and back.session.world_flags==session.world_flags,"state drift")
                    require(f.read_viewport(first.session,radius=0).payload.payload_sha256==cells[b]["dat_sha256"],"landing payload")
                    key="test-only-"+str(r["line"])
                    f.save_game(key,first.session);independent=facade()
                    reopen=independent.continue_game(key)
                    require(reopen==first.session,"landing save")
                    off2=independent.move_one_cell(reopen,destination=q)
                    back2=independent.move_one_cell(off2.session,destination=target)
                    require(off2.session==off.session and back2.session==back.session and back2.resolution.warp_triggered,"independent replay")
                    f.save_game(key+"-return",back.session)
                    require(independent.continue_game(key+"-return")==back.session,"return save")
                    report.update(status="ISOLATED_ROUNDTRIP",seed=[start.floor_id,start.x,start.y],
                                  step_off=[q.floor_id,q.x,q.y],temporary_save_reopened=True,independent_return_replay=True)
                    break
                if report["status"]=="ISOLATED_ROUNDTRIP":break
            reports.append(report)
    require(old.maps==topology.maps and topology.legacy_warps[:len(old.legacy_warps)]==old.legacy_warps
            and all(old.active_warp_at(MapPosition(*r["origin"])) is None for r in records),"base mutated")
    return dict(schema="stoneage.map-world.local-reciprocal-runtime.r1",rows=reports,
                static_points=[dict(point=p,steps=ss) for p,ss in sorted(points.items())],
                selected_records=100,static_usable_endpoints=len(usable),test_only_edges=len(edges),
                held_static_lines=sorted({r["line"] for r in records}-{r["line"] for r in admitted}),
                roundtrips=sum(r["status"]=="ISOLATED_ROUNDTRIP" for r in reports),
                synthetic_test_origins=True,temporary_saves_only=True,production_topology_changed=False,
                original_deployment_verified=False,legitimate_external_ingress_verified=False,
                new_active_edges=0,actual_arrivals=[])

def run(bundle,client,npc,server,setup,mapset,adrn):
    return stack_run(bundle,client,npc,server,setup,mapset,adrn,include_five=True,
        include_server=True,include_residual_server=True,include_residual_client=True,
        owner_direct=True,inspect_stack=inspect)["runtime_viewport"]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn),sort_keys=True))
