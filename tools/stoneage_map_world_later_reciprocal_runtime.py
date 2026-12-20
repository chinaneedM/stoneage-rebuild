"""Test-only later configuration runtime reference.

Explicit synthetic adjacent test origins, never legitimate player arrivals.
Temporary saves, no launcher integration or persistent topology promotion.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import tempfile
from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_exact_reciprocal_batch import load,inspect as static_inspect
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology,LegacyWarpEdge
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-EXACT-RECIPROCAL-BATCH-CI-20261220.json"

def isolated_stack(stack,records):
    old=stack.world_adapter.topology
    require(len(old.maps)==1067 and len(records)==46,"isolated scope")
    edges=[]
    for r in records:
        a,b=MapPosition(*r["origin"]),MapPosition(*r["destination"])
        require(old.is_valid_position(a) and old.is_valid_position(b) and old.active_warp_at(a) is None,
                "existing topology conflict")
        edges.append(LegacyWarpEdge(source=a,destination=b,time_token=None,active=True))
    new=HistoricalWorldTopology.from_provenance_maps(old.maps,legacy_warps=old.legacy_warps+tuple(edges))
    adapter=stack.world_adapter
    raw=dict(adapter.profile.raw);world=dict(raw["world"])
    world["active_classic_warp_count"]=len(new.legacy_warps);raw["world"]=world
    profile=replace(adapter.profile,raw=raw)
    candidate=replace(adapter,profile=profile,runtime=replace(adapter.runtime,topology=new))
    candidate._validate()
    require(new.maps==old.maps and new.legacy_warps[:-46]==old.legacy_warps,"base topology changed")
    return replace(stack,profile=profile,world_adapter=candidate)

def nonportal_neighbors(topology,point,steps,field):
    return [MapPosition(point.floor_id,*s["neighbor"]) for s in steps if s[field] and
            topology.active_warp_at(MapPosition(point.floor_id,*s["neighbor"])) is None]

def inspect(stack):
    prior=json.loads(RECEIPT.read_bytes())
    require(prior["source_head"]=="a82f7969fd363ccc30d444086c5c5425cbfcc68e"
            and prior["job_id"]==156271572959,"static receipt identity")
    actual=static_inspect(stack)
    require(json.loads(json.dumps(actual,sort_keys=True))==prior["result"],"actual static receipt drift")
    records,cells=load()
    isolated=isolated_stack(stack,records)
    topology=isolated.world_adapter.topology
    point_rows={tuple(p["point"]):p for p in actual["points"]}
    results=[]
    with tempfile.TemporaryDirectory(prefix="stoneage-later-config-test-only-") as tmp:
        def facade():
            return LocalApplicationFacade(LocalRuntimeSessionCoordinator(
                stack=isolated,persistence=LocalFilesystemPersistenceStore(Path(tmp))))
        for row in records:
            a,b=row["origin"],row["destination"]
            source,target=MapPosition(*a),MapPosition(*b)
            f=facade();seed=f.new_game(1)
            origins=nonportal_neighbors(topology,source,point_rows[a]["steps"],"inward")
            departures=nonportal_neighbors(topology,target,point_rows[b]["steps"],"outward")
            report=dict(line=row["line"],origin=a,destination=b,
                        synthetic_adjacent_seed=True,status="NO_ROUNDTRIP")
            for start in origins:
                session=replace(seed,player_position=start)
                first=f.move_one_cell(session,destination=source)
                if not (first.resolution.moved and first.resolution.warp_triggered
                        and first.session.player_position==target):
                    continue
                for q in departures:
                    off=f.move_one_cell(first.session,destination=q)
                    if not (off.resolution.moved and not off.resolution.warp_triggered
                            and off.session.player_position==q):
                        continue
                    back=f.move_one_cell(off.session,destination=target)
                    if not (back.resolution.moved and back.resolution.warp_triggered
                            and back.session.player_position==source):
                        continue
                    require(back.session.player_state==session.player_state
                            and back.session.world_flags==session.world_flags,"unrelated state changed")
                    region=f.read_viewport(first.session,radius=0)
                    require(region.payload.payload_sha256==cells[b]["dat_sha256"],"landing payload drift")
                    key="test-only-"+str(row["line"])
                    f.save_game(key,first.session)
                    independent=facade()
                    reopened=independent.continue_game(key)
                    require(reopened==first.session,"temporary landing save drift")
                    off2=independent.move_one_cell(reopened,destination=q)
                    back2=independent.move_one_cell(off2.session,destination=target)
                    require(off2.session==off.session and back2.session==back.session
                            and back2.resolution.warp_triggered,"independent return replay")
                    f.save_game(key+"-return",back.session)
                    require(independent.continue_game(key+"-return")==back.session,"temporary return save drift")
                    report.update(status="ISOLATED_ROUNDTRIP",seed=[start.floor_id,start.x,start.y],
                                  step_off=[q.floor_id,q.x,q.y],independent_return_replay=True,
                                  temporary_save_reopened=True)
                    break
                if report["status"]=="ISOLATED_ROUNDTRIP":
                    break
            results.append(report)
    require(all(stack.world_adapter.topology.active_warp_at(MapPosition(*r["origin"])) is None
                for r in records),"original isolated stack mutated")
    return dict(schema="stoneage.map-world.later-reciprocal-runtime.r1",rows=results,
                test_only_edges=46,roundtrips=sum(r["status"]=="ISOLATED_ROUNDTRIP" for r in results),
                synthetic_test_origins=True,temporary_saves_only=True,production_topology_changed=False,
                legitimate_external_ingress_verified=False,original_deployment_verified=False,
                original_native_execution_verified=False,new_active_edges=0,actual_arrivals=[])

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
