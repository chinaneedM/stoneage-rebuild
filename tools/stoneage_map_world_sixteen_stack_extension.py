"""Exercise the actual unified local runtime stack with 16 qualified added DATs.

Map-only candidate: preserve original event planes and collision routes;
do not add unverified warps, alter the production bootstrap, or create saves.
"""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import tempfile
from tools.stoneage_map_world_exact_pair_extension import extend_adapter, ROOT
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map08_private_dat_batch import extract
from tools.stoneage_private_scene_source_r2 import qualify_carrier
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file, WorldRegionRequest
from tools.stoneage_recovered25_world_profile_adapter import Recovered25WorldProfileAdapter
from tools.stoneage_recovered25_local_runtime_stack import Recovered25LocalRuntimeStack
from tools.stoneage_versioned_world_manifest import VersionedWorldFloor, VersionedWorldSemanticCoverage
from tools.stoneage_world_content_coverage_probe import _npc_floor_counts, _encounter_floor_counts
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_recovered25_collision_router import SERVER_PROVIDER_KIND, CLIENT_PROVIDER_KIND
from tools.stoneage_server_static_map import parse_ls2map
from tools.stoneage_map_world_start import player_state, load_initial_stone

RECEIPT="research/recovered/STONEAGE-MAP-WORLD-TWENTY-VISUAL-CI-20261219.json"
SERVER_FLOORS={5580,30607}
HELD={5576,5582,30689,7451}
EXPECTED={40,5580,7425,7453,7454,8016,8025,9032,30607,60033,60034,60047,60301,60312,60338,60343}


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def select(receipt):
    result=receipt["result"]
    require(receipt["checks_passed"]==5 and receipt["job_id"]==155777627359,
            "visual receipt identity")
    ids=set(result["complete_same_source_sampled_floors"])
    require(ids==set(result["collision_candidate_floors"])==EXPECTED|HELD and
            len(result["rows"])==20,"visual/collision scope drift")
    require(all(len(r["sample_frames"])==2 and not r["missing_same_source_pixels"]
                and not r["collision_conflicts"] for r in result["rows"]),"candidate failure")
    return {r["floor"]:r for r in result["rows"] if r["floor"] in EXPECTED}


def run(bundle,client,npc,server,setup,mapset,adrn,*,include_held=False):
    qualify_carrier(bundle)
    receipt=json.loads((ROOT/RECEIPT).read_bytes())
    selected=select(receipt)
    if include_held:
        selected.update({r["floor"]:r for r in receipt["result"]["rows"] if r["floor"] in HELD})
    expected=set(selected)
    server_floors=set(SERVER_FLOORS)
    policy={}
    audit=[]
    source=json.loads(pinned(ROOT/"research/recovered/STONEAGE-MAP08-955-DAT-SOURCE-ACQUISITION-R1.json",
                           "0dc27e9528a48847f9d9b8cbfff09c9921ab7daf"))
    pins={}
    for f,row in selected.items():
        name=str(f)+".dat"
        d=source["members"][name]
        require(d["sha256"]==row["source_sha256"],"visual/source hash")
        pins[name]=(d["bytes"],d["sha256"])
    original=extract(bundle,pins)
    if include_held:
        from tools.stoneage_map_world_twenty_stack_extension import inspect_held
        audit,policy,extra_server=inspect_held(server,original)
        server_floors.update(extra_server)
    npc_count,warp_count=_npc_floor_counts(npc,expected)
    _,enc,active=_encounter_floor_counts(server.parent,setup)
    rows=[]
    for f,row in sorted(selected.items()):
        w,h=row["geometry"]
        semantic=VersionedWorldSemanticCoverage("recovered25",f in server_floors,
            npc_count[f],warp_count[f],enc[f],active[f])
        rows.append(VersionedWorldFloor(f,str(f)+".dat",w,h,row["source_sha256"],semantic))
    profile=load_runtime_bootstrap_file(ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
    base=Recovered25WorldProfileAdapter.from_repository(profile)
    candidate=extend_adapter(base,rows,expected_ids=expected,evidence_ref=RECEIPT,
        evidence_kind="RECOVERED25_SAME_SOURCE_VISUAL_AND_COLLISION_CANDIDATE")
    with tempfile.TemporaryDirectory(prefix="stoneage-sixteen-stack-") as tmp:
        root=Path(tmp)
        for path in client.rglob("*"):
            if not path.is_file():continue
            rel=path.relative_to(client)
            if path.name.lower() in pins:continue
            target=root/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            target.symlink_to(path.resolve())
        for name,raw in original.items():
            (root/name).write_bytes(raw)
        stone=load_initial_stone(setup)
        stack=Recovered25LocalRuntimeStack.from_verified_bundle(profile=candidate.profile,
            world_adapter=candidate,player_state_factory=lambda ordinal:player_state(ordinal,initial_stone=stone),
            client_dat_dir=root,npc_dir=npc,setup=setup,server_map_root=server,mapset_path=mapset,
            client_adrn_path=adrn,client_dat_source_policy=policy)
        require(stack.collision_router.floor_ids==frozenset(candidate.topology.maps),"router closure")
        require(sha256(mapset.read_bytes()).hexdigest()=="efc0b793c901509e6387697c6b2c2a706bd7b9a2af09f1260b592566299cc7a6","mapset identity")
        results=[]
        for row in rows:
            f=row.floor_id
            w,h,t,p,e=parse_dat(root/row.path)
            region=stack.region_provider.materialize_region(WorldRegionRequest(
                floor_id=f,x1=0,y1=0,x2=w-1,y2=h-1,world_profile="recovered25")).payload
            require((region.tile_ids,region.object_ids,region.event_ids)==(tuple(t),tuple(p),tuple(e)),"full DAT planes")
            route=stack.collision_router.route_for_floor(f)
            require(route.provider_kind==(SERVER_PROVIDER_KIND if f in server_floors else CLIENT_PROVIDER_KIND),
                    "unexpected source route: "+str(f))
            if f in server_floors:
                chosen=stack.collision_provider.floors[f].selected_source
                server_map=parse_ls2map(chosen.path.read_bytes())
                require(server_map.tile_ids==tuple(t) and server_map.object_ids==tuple(p),"server/client layers diverge")
            allowed=blocked=0
            for y in range(min(h,8)):
                for x in range(min(w-1,8)):
                    verdict=stack.collision_router.routed_step_verdict(origin=MapPosition(f,x,y),
                        destination=MapPosition(f,x+1,y)).decision
                    if verdict.allowed:allowed+=1
                    else:blocked+=1
            results.append(dict(floor=f,source_kind=route.provider_kind,full_DAT_planes=True,
                                allowed=allowed,blocked=blocked))
        births=[stack.fresh_start_factory.create_fresh_start(candidate.profile,i) for i in range(1,5)]
        require([b.position for b in births]==list(base.hometown_positions().values()),"birth regression")
    return dict(schema=("stoneage.map-world.twenty-stack-extension.r1" if include_held else
                        "stoneage.map-world.sixteen-stack-extension.r1"),base_count=826,
                candidate_count=len(candidate.topology.maps),actual_stack_constructed=True,
                collision_routes_closed=True,old_maps_and_warps_unchanged=True,
                birth_seeds_verified=4,rows=results,held=[] if include_held else sorted(HELD),source_policy_audit=audit,actual_arrivals=[],
                production_bootstrap_changed=False,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn),sort_keys=True))
